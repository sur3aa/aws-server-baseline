# AWS server baseline

![You reach the server through Session Manager. Traffic from the internet stops at the edge of the private network](assets/hero.svg)

[![tests](https://github.com/sur3aa/aws-server-baseline/actions/workflows/tests.yml/badge.svg)](https://github.com/sur3aa/aws-server-baseline/actions/workflows/tests.yml)

One small Linux server on AWS, set up safely from the start: no open ports, no SSH keys, an encrypted disk, and an email when it goes down.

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

Confirm the email from AWS, or the alarms will not reach you. Then connect:

```bash
$(tofu output -raw connect)
```

## Decisions

- **Session Manager instead of SSH.** There is no port to attack and no key to lose, and IAM decides who gets in.
- **A public address with nothing open.** A private subnet would be stricter, but it needs a NAT gateway or VPC endpoints, which cost more than this server. I would choose the private subnet for company data.
- **Missing data counts as down.** A stopped server sends no data. By default the alarm would ignore that.
- **A new image does not replace the server.** Otherwise a routine `apply` could rebuild it without warning.

## Limits

- One server in one zone. If the zone fails, so does the server.
- State is stored on your computer. A team should use a shared, encrypted backend.
- No backups. Add AWS Backup before storing anything important.

## Tests

`tofu test` uses a pretend AWS, so it needs no account and costs nothing. The tests fail if someone turns off disk encryption, the metadata token or the stopped-server alarm. GitHub also rejects any inbound rule or SSH key.

It has not been applied to a live AWS account yet.

## Credits

Made by Malik Nakoa. MIT licence.
