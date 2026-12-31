variable "name" {
  description = "Short name used for every resource."
  type        = string
  default     = "baseline"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,20}$", var.name))
    error_message = "Use 3 to 21 lowercase letters, numbers or hyphens, starting with a letter."
  }
}

variable "region" {
  description = "AWS region."
  type        = string
  default     = "ap-southeast-2"
}

variable "alert_email" {
  description = "Where alarms are sent. AWS emails a link that must be confirmed first."
  type        = string

  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+\\.[^@ ]+$", var.alert_email))
    error_message = "Enter a valid email address."
  }
}

variable "instance_type" {
  description = "Server size. It must be an ARM type, because the image is ARM."
  type        = string
  default     = "t4g.micro"

  validation {
    condition     = can(regex("^[a-z]+[0-9]+g[a-z]*\\.", var.instance_type))
    error_message = "Choose an ARM (Graviton) type such as t4g.micro."
  }
}

variable "log_retention_days" {
  description = "How long network logs are kept."
  type        = number
  default     = 30
}
