output "instance_id" {
  description = "ID of the server."
  value       = aws_instance.server.id
}

output "connect" {
  description = "Opens a shell on the server without SSH."
  value       = "aws ssm start-session --target ${aws_instance.server.id} --region ${var.region}"
}
