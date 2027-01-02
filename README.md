# AWS server baseline

![You reach the server through Session Manager. Traffic from the internet stops at the edge of the private network](assets/hero.svg)

[![tests](https://github.com/sur3aa/aws-server-baseline/actions/workflows/tests.yml/badge.svg)](https://github.com/sur3aa/aws-server-baseline/actions/workflows/tests.yml)

One small Linux server on AWS, set up safely from the start: no open ports, no SSH keys, an encrypted disk, an email when it goes down, and a plan that notices when someone changes it by hand.

It is written in the Terraform language and tested with [OpenTofu](https://opentofu.org/).

## What it builds

| Part | Setting |
| --- | --- |
| Access | Session Manager only. No inbound rule and no SSH key |
| Network | Its own VPC, with HTTPS as the only outbound rule |
| Server | Amazon Linux 2023, encrypted disk, metadata token required |
| Alarms | Email when the server is down or CPU stays above 80% |
| Logs | Refused connections, kept for 30 days |

## Use it

You need OpenTofu 1.8 or newer, the AWS CLI with the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html), and an AWS account.

**This creates resources that AWS charges for.** Read the plan before you say yes, and run `tofu destroy` when you finish.

```bash
git clone https://github.com/sur3aa/aws-server-baseline
cd aws-server-baseline
tofu init
tofu apply -var="alert_email=you@example.com"
```

Confirm the email from AWS, or the alarms won't reach you. Then connect:

```bash
$(tofu output -raw connect)
```

## If someone changes it by hand

Someone opens SSH "just for a minute" and forgets. Does the next `tofu plan` say so? In my first version it didn't, because a plan only compares what it created.

Now a test makes 14 changes by hand, such as opening SSH, making the server an administrator and silencing the alarm. The plan has to notice each one, and `apply` has to undo it. [The seven it used to miss, and why](docs/decisions.md).

## Limits

- One server in one zone. If the zone fails, so does the server.
- State is stored on your computer. A team should use a shared, encrypted backend.
- No backups. Add AWS Backup before storing anything important.

## Tests

`tofu test` uses a pretend AWS, so it needs no account and costs nothing. It checks the disk, the metadata token, the one outbound rule, the logs, and that both alarms reach the address you gave. GitHub also rejects any inbound rule or SSH key.

A second test runs the same code against [moto](https://docs.getmoto.org/), which remembers changes, to check the ones made by hand.

Then [`tests/break_it.py`](tests/break_it.py) puts in 24 faults, one at a time: an unencrypted disk, an alarm that emails nobody, a protection taken away. The tests have to notice every one.

It hasn't been applied to a live AWS account yet.

## Licence

MIT
