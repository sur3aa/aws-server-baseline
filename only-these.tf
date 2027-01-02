# A plan only compares the things it created. Without this file, a rule or policy that someone
# adds by hand is invisible to it. These say "only these, and nothing else".

resource "aws_vpc_security_group_rules_exclusive" "server" {
  security_group_id = aws_security_group.server.id
  ingress_rule_ids  = []
  egress_rule_ids   = [aws_vpc_security_group_egress_rule.https.id]
}

resource "aws_iam_role_policy_attachments_exclusive" "server" {
  role_name   = aws_iam_role.server.name
  policy_arns = [aws_iam_role_policy_attachment.session_manager.policy_arn]
}

resource "aws_iam_role_policies_exclusive" "server" {
  role_name    = aws_iam_role.server.name
  policy_names = []
}

# The role that writes the network logs needs the same. It is easy to forget, so it's a good place to hide access.
resource "aws_iam_role_policy_attachments_exclusive" "flow_logs" {
  role_name   = aws_iam_role.flow_logs.name
  policy_arns = []
}

resource "aws_iam_role_policies_exclusive" "flow_logs" {
  role_name    = aws_iam_role.flow_logs.name
  policy_names = [aws_iam_role_policy.flow_logs.name]
}
