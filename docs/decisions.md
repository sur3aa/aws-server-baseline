# Decisions

## The plan didn't notice an open SSH port

I expected `tofu plan` to show any change made outside the code. It doesn't. It compares the things it created, so a *new* rule or policy is invisible to it.

[tests/drift.py](../tests/drift.py) makes 14 changes by hand and asks the plan about each one. Seven of them went unseen at some point:

| Changed by hand | Before | Now noticed by |
| --- | --- | --- |
| SSH opened to everyone | Missed | `aws_vpc_security_group_rules_exclusive` |
| All outbound traffic allowed | Missed | `aws_vpc_security_group_rules_exclusive` |
| Remote Desktop opened in the default group | Missed | `ingress = []` on the default group |
| The server made an administrator | Missed | `aws_iam_role_policy_attachments_exclusive` |
| A hidden policy put in the server's role | Missed | `aws_iam_role_policies_exclusive` |
| The network log's role made an administrator | Missed | `aws_iam_role_policy_attachments_exclusive` |
| A hidden policy put in the network log's role | Missed | `aws_iam_role_policies_exclusive` |
| The alarm deleted, or silenced | Noticed | The alarm itself |
| The role opened to another AWS account | Noticed | The role itself |
| The metadata token made optional | Noticed | The server itself |
| The network log stopped, or kept for one day | Noticed | The log itself |
| The email subscription removed | Noticed | The subscription itself |

`tofu apply` also undoes all 14.

I protected the server's role first and forgot that there are two. The role that writes the network logs had the same gap until v0.3.0, and a role nobody looks at is a good place to hide access.

The default group was the surprise. AWS's provider removes its rules once, when it first takes the group over. After that, leaving the lists out means "don't look", while empty lists mean "there should be none".

This only notices when someone runs a plan. To be told within a day, run `tofu plan -detailed-exitcode` on a schedule: it leaves with 2 when something differs. To be told within minutes, use AWS Config or GuardDuty.

## Session Manager instead of SSH

There's no port to attack and no key to lose. IAM decides who gets in, and CloudTrail records each session. If the agent on the server breaks, though, there's no second way in: you'd attach the disk to another server.

## A public address with nothing open

A private subnet would be stricter, but it needs a NAT gateway or three VPC endpoints, and either costs more than this server. I'd choose the private subnet for company data.

## Missing data counts as down

A stopped server sends no data. By default the alarm would show "insufficient data" and email nobody.

## A new image doesn't replace the server

Otherwise a routine `apply` could rebuild it without warning. The cost is that someone has to install updates, or replace the server on purpose.

## What the tests can't show

They use pretend versions of AWS. [OpenTofu's](https://opentofu.org/docs/cli/commands/test/) checks the settings, and [moto](https://docs.getmoto.org/) remembers changes between steps. Neither starts a real server, so they can't show that Session Manager connects or that an email arrives. moto also loses a server's security group when it has a public address, so the hand-made changes test doesn't look at that one field.
