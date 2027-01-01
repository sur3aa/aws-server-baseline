"""Changes the server's setup by hand, the way someone in a hurry would, and checks that the plan notices.

Uses moto, a pretend AWS that remembers what was done to it. No account, no cost.

    pip install "moto[server]" boto3
    python tests/drift.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:5000"
os.environ.update(AWS_ENDPOINT_URL=URL, AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test",
                  AWS_DEFAULT_REGION="ap-southeast-2", AWS_EC2_METADATA_DISABLED="true",
                  TF_VAR_alert_email="alerts@example.com", TF_IN_AUTOMATION="1", MOTO_IAM_LOAD_MANAGED_POLICIES="true")
import boto3  # noqa: E402  (it reads the address above)

ec2, iam, cloudwatch = boto3.client("ec2"), boto3.client("iam"), boto3.client("cloudwatch")
ANYWHERE = [{"CidrIp": "0.0.0.0/0"}]


def tofu(*args, ok=(0,)):
    r = subprocess.run(["tofu", *args, "-no-color", "-input=false"], text=True, capture_output=True)
    if r.returncode not in ok:
        sys.exit(f"tofu {args[0]} failed:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r


def changes():
    """What the next apply would touch."""
    tofu("plan", "-out=drift.tfplan")
    plan = json.loads(tofu("show", "-json", "drift.tfplan").stdout)
    found = []
    for r in plan.get("resource_changes", []):
        before, after = r["change"]["before"] or {}, r["change"]["after"] or {}
        # moto forgets a server's security group when it also has a public address. AWS doesn't.
        different = {k for k in before.keys() | after.keys() if before.get(k) != after.get(k)} - {"vpc_security_group_ids"}
        if r["change"]["actions"] not in (["no-op"], ["read"]) and different:
            found.append(r["address"])
    return found


def group():
    return ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": ["baseline-server"]}])["SecurityGroups"][0]["GroupId"]


def open_ssh():
    ec2.authorize_security_group_ingress(GroupId=group(), IpPermissions=[
        {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": ANYWHERE}])


def open_everything_out():
    ec2.authorize_security_group_egress(GroupId=group(), IpPermissions=[{"IpProtocol": "-1", "IpRanges": ANYWHERE}])


def open_the_default_group():
    vpc = ec2.describe_vpcs(Filters=[{"Name": "tag:Name", "Values": ["baseline"]}])["Vpcs"][0]["VpcId"]
    default = ec2.describe_security_groups(Filters=[{"Name": "vpc-id", "Values": [vpc]}, {"Name": "group-name", "Values": ["default"]}])
    ec2.authorize_security_group_ingress(GroupId=default["SecurityGroups"][0]["GroupId"], IpPermissions=[
        {"IpProtocol": "tcp", "FromPort": 3389, "ToPort": 3389, "IpRanges": ANYWHERE}])


def make_the_server_an_admin():
    iam.attach_role_policy(RoleName="baseline-server", PolicyArn="arn:aws:iam::aws:policy/AdministratorAccess")


def hide_a_policy_in_the_role():
    iam.put_role_policy(RoleName="baseline-server", PolicyName="temp", PolicyDocument=json.dumps(
        {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "s3:*", "Resource": "*"}]}))


def delete_the_alarm():
    cloudwatch.delete_alarms(AlarmNames=["baseline-server-down"])


def silence_the_alarm():
    cloudwatch.disable_alarm_actions(AlarmNames=["baseline-server-down"])


BY_HAND = [open_ssh, open_everything_out, open_the_default_group, make_the_server_an_admin,
           hide_a_policy_in_the_role, delete_the_alarm, silence_the_alarm]


def main():
    moto = subprocess.Popen([sys.executable, "-m", "moto.server", "-p", "5000"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(URL, timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        tofu("apply", "-auto-approve")
        if changes():
            sys.exit(f"A plan straight after an apply should be empty, but it changes {changes()}")
        missed = 0
        for change in BY_HAND:
            change()
            noticed = changes()
            tofu("apply", "-auto-approve")
            left = changes()
            missed += not noticed or bool(left)
            print(f"{change.__name__.replace('_', ' '):28} {', '.join(noticed) or 'MISSED'}{'  NOT REPAIRED' if left else ''}", flush=True)
        return 1 if missed else 0
    finally:
        moto.terminate()


if __name__ == "__main__":
    sys.exit(main())
