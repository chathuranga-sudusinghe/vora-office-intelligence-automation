terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "domain_name" {
  type = string
}

variable "validation_record_fqdns" {
  type = list(string)
}

resource "aws_acm_certificate" "this" {
  domain_name               = var.domain_name
  validation_method         = "DNS"
  key_algorithm             = "RSA_2048"
  subject_alternative_names = []

  lifecycle {
    prevent_destroy       = true
    create_before_destroy = true
  }
}

resource "aws_acm_certificate_validation" "this" {
  certificate_arn         = aws_acm_certificate.this.arn
  validation_record_fqdns = var.validation_record_fqdns
}

output "domain_validation_options" {
  value = aws_acm_certificate.this.domain_validation_options
}

output "validated_certificate_arn" {
  value = aws_acm_certificate_validation.this.certificate_arn
}
