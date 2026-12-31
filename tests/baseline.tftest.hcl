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
}

run "only_https_leaves" {
  command = plan

  assert {
    condition     = aws_vpc_security_group_egress_rule.https.from_port == 443 && aws_vpc_security_group_egress_rule.https.to_port == 443
    error_message = "Only port 443 may be open outbound."
  }
}

run "a_stopped_server_raises_the_alarm" {
  command = plan

  assert {
    condition     = aws_cloudwatch_metric_alarm.down.treat_missing_data == "breaching"
    error_message = "Missing data must count as down."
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
