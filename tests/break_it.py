"""Put one fault at a time into the setup, and check that the tests notice.

    python tests/break_it.py

Needs tofu, moto and boto3. No AWS account.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# What tofu test has to notice.
SETTINGS = [
    ("the disk isn't encrypted", "server.tf", "encrypted   = true", "encrypted   = false"),
    ("credentials can be read without a token", "server.tf", 'http_tokens                 = "required"', 'http_tokens                 = "optional"'),
    ("the token can leave the server", "server.tf", "hop_limit = 1", "hop_limit = 2"),
    ("the server's role is an administrator", "server.tf", "policy/AmazonSSMManagedInstanceCore", "policy/AdministratorAccess"),
    ("the server is in the wrong group", "server.tf", "[aws_security_group.server.id]", "[aws_default_security_group.main.id]"),
    ("plain HTTP may leave", "network.tf", "from_port         = 443", "from_port         = 80"),
    ("everything may leave", "network.tf", 'ip_protocol       = "tcp"', 'ip_protocol       = "-1"'),
    ("a stopped server is quiet", "monitoring.tf", 'treat_missing_data = "breaching"', 'treat_missing_data = "missing"'),
    ("the down alarm emails nobody", "monitoring.tf", 'treat_missing_data = "breaching"\n  alarm_actions      = [aws_sns_topic.alerts.arn]',
     'treat_missing_data = "breaching"\n  alarm_actions      = []'),
    ("no email when the server is back", "monitoring.tf", "ok_actions         = [aws_sns_topic.alerts.arn]", "ok_actions         = []"),
    ("the down alarm watches the CPU", "monitoring.tf", '"StatusCheckFailed"', '"CPUUtilization"'),
    ("the CPU alarm emails nobody", "monitoring.tf", "alarm_actions       = [aws_sns_topic.alerts.arn]", "alarm_actions       = []"),
    ("the CPU alarm waits for 99%", "monitoring.tf", "threshold           = 80", "threshold           = 99"),
    ("emails go to somebody else", "monitoring.tf", "= var.alert_email", '= "someone@example.org"'),
    ("accepted traffic is logged, not refused", "monitoring.tf", '"REJECT"', '"ACCEPT"'),
    ("logs are kept for one day", "variables.tf", "default     = 30", "default     = 1"),
    ("any text will do for the email", "variables.tf", 'can(regex("^[^@ ]+@[^@ ]+\\\\.[^@ ]+$", var.alert_email))', "length(var.alert_email) > 0"),
    ("an Intel server is allowed", "variables.tf", "[0-9]+g[a-z]*", "[0-9]+[a-z]*"),
]

# What the plan has to stop seeing when its protection is gone: (file, part to take out, change made by hand).
PROTECTION = [
    ("only-these.tf", 'resource "aws_vpc_security_group_rules_exclusive" "server"', "open_ssh"),
    ("only-these.tf", 'resource "aws_iam_role_policy_attachments_exclusive" "server"', "make_the_server_an_admin"),
    ("only-these.tf", 'resource "aws_iam_role_policies_exclusive" "server"', "hide_a_policy_in_the_role"),
    ("only-these.tf", 'resource "aws_iam_role_policy_attachments_exclusive" "flow_logs"', "make_the_logs_role_an_admin"),
    ("only-these.tf", 'resource "aws_iam_role_policies_exclusive" "flow_logs"', "hide_a_policy_in_the_logs_role"),
    ("network.tf", "  ingress = []\n", "open_the_default_group"),
]


def run(*command):
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def settings_noticed():
    r = run("tofu", "test", "-no-color")
    if r.returncode and "Test assertion failed" not in r.stdout + r.stderr and "Missing expected failure" not in r.stdout + r.stderr:
        sys.exit(r.stdout + r.stderr)  # it broke in some other way, which proves nothing
    return r.returncode != 0


def by_hand_missed(change):
    for state in ROOT.glob("terraform.tfstate*"):
        state.unlink()
    r = run(sys.executable, "tests/drift.py", change)
    if r.returncode and "MISSED" not in r.stdout:
        sys.exit(r.stdout + r.stderr)
    return r.returncode != 0


def broken(file, old, new, check):
    path = ROOT / file
    good = path.read_bytes()
    text = good.decode("utf-8").replace("\r\n", "\n")
    if text.count(old) != 1:
        sys.exit(f"{old!r} is in {file} {text.count(old)} times, not once")
    try:
        path.write_bytes(text.replace(old, new).encode("utf-8"))
        return check()
    finally:
        path.write_bytes(good)


def whole_block(file, start):
    """The resource that begins with this line, up to its closing brace."""
    text = (ROOT / file).read_text(encoding="utf-8")
    if not start.startswith("resource"):
        return start
    return text[text.index(start):].split("\n}\n")[0] + "\n}\n"


def main():
    if settings_noticed():
        sys.exit("tofu test fails before anything is broken")
    results = [(name, broken(file, old, new, settings_noticed)) for name, file, old, new in SETTINGS]
    for file, start, change in PROTECTION:
        name = f"nothing looks for: {change.replace('_', ' ')}"
        results.append((name, broken(file, whole_block(file, start), "", lambda: by_hand_missed(change))))
    for name, noticed in results:
        print("noticed " if noticed else "MISSED  ", name)
    print(f"\n{sum(n for _, n in results)} of {len(results)} faults noticed")
    sys.exit(not all(n for _, n in results))


if __name__ == "__main__":
    main()
