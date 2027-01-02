# Uses a pretend AWS, so the tests need no account and cost nothing.
mock_provider "aws" {
  mock_resource "aws_sns_topic" {
    defaults = {
      arn = "arn:aws:sns:ap-southeast-2:123456789012:alerts"
    }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = {
      arn = "arn:aws:logs:ap-southeast-2:123456789012:log-group:network"
    }
  }
  mock_resource "aws_iam_role" {
    defaults = {
      arn = "arn:aws:iam::123456789012:role/mock"
    }
  }
}

variables {
  alert_email = "alerts@example.com"
}

run "server_is_locked_down" {
  command = plan

  assert {
    condition     = aws_instance.server.metadata_options[0].http_tokens == "required"
    error_message = "The metadata service must require a token."
  }
  assert {
    condition     = aws_instance.server.root_block_device[0].encrypted
    error_message = "The disk must be encrypted."
  }
  assert {
    condition     = aws_instance.server.metadata_options[0].http_put_response_hop_limit == 1
    error_message = "The token must not leave the server."
  }
}

run "only_https_leaves" {
  command = plan

  assert {
    condition     = aws_vpc_security_group_egress_rule.https.from_port == 443 && aws_vpc_security_group_egress_rule.https.to_port == 443
    error_message = "Only port 443 may be open outbound."
  }
  assert {
    condition     = aws_vpc_security_group_egress_rule.https.ip_protocol == "tcp"
    error_message = "Only TCP may leave."
  }
}

run "a_stopped_server_raises_the_alarm" {
  command = plan

  assert {
    condition     = aws_cloudwatch_metric_alarm.down.treat_missing_data == "breaching"
    error_message = "Missing data must count as down."
  }
}

# These need names that AWS hands out, so the pretend AWS has to build everything first.
run "the_alarms_reach_a_person" {
  command = apply

  assert {
    condition = alltrue([for a in [aws_cloudwatch_metric_alarm.down, aws_cloudwatch_metric_alarm.cpu] :
    a.alarm_actions == toset([aws_sns_topic.alerts.arn]) && a.dimensions["InstanceId"] == aws_instance.server.id])
    error_message = "Both alarms must watch this server and send to the alerts topic."
  }
  assert {
    condition     = aws_cloudwatch_metric_alarm.down.ok_actions == toset([aws_sns_topic.alerts.arn])
    error_message = "There must be an email when the server is back."
  }
  assert {
    condition     = aws_sns_topic_subscription.email.endpoint == var.alert_email && aws_sns_topic_subscription.email.topic_arn == aws_sns_topic.alerts.arn
    error_message = "The alerts topic must send to the address that was given."
  }
  assert {
    condition     = aws_cloudwatch_metric_alarm.down.metric_name == "StatusCheckFailed" && aws_cloudwatch_metric_alarm.down.period * aws_cloudwatch_metric_alarm.down.evaluation_periods == 180
    error_message = "The server counts as down after 3 minutes of failed checks."
  }
  assert {
    condition     = aws_cloudwatch_metric_alarm.cpu.threshold == 80 && aws_cloudwatch_metric_alarm.cpu.period * aws_cloudwatch_metric_alarm.cpu.evaluation_periods == 900
    error_message = "The CPU alarm is for 80% over 15 minutes."
  }
}

run "refused_connections_are_recorded" {
  command = apply

  assert {
    condition     = aws_flow_log.rejected.traffic_type == "REJECT" && aws_flow_log.rejected.log_destination == aws_cloudwatch_log_group.network.arn
    error_message = "Refused connections must go to the log group."
  }
  assert {
    condition     = aws_cloudwatch_log_group.network.retention_in_days == 30
    error_message = "Logs are kept for 30 days unless someone chooses otherwise."
  }
}

run "the_server_can_be_reached_only_through_session_manager" {
  command = apply

  assert {
    condition     = aws_iam_role_policy_attachment.session_manager.policy_arn == "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
    error_message = "The server's role is for Session Manager and nothing else."
  }
  assert {
    condition     = aws_instance.server.vpc_security_group_ids == toset([aws_security_group.server.id])
    error_message = "The server must be in its own security group."
  }
  assert {
    condition     = output.connect == "aws ssm start-session --target ${aws_instance.server.id} --region ${var.region}"
    error_message = "The connect command must go through Session Manager."
  }
}

run "rejects_a_bad_email" {
  command = plan
  variables {
    alert_email = "not-an-email"
  }
  expect_failures = [var.alert_email]
}

run "rejects_an_intel_server_type" {
  command = plan
  variables {
    instance_type = "t3.micro"
  }
  expect_failures = [var.instance_type]
}
