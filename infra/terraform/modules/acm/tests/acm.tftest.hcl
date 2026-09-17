mock_provider "aws" {}
variables {
  domain_name             = "oiap.vora-technologies.com"
  validation_record_fqdns = ["_test.oiap.vora-technologies.com."]
}
run "dedicated_certificate" {
  command = plan
  assert {
    condition     = aws_acm_certificate.this.domain_name == var.domain_name && length(aws_acm_certificate.this.subject_alternative_names) == 0 && aws_acm_certificate.this.validation_method == "DNS" && aws_acm_certificate.this.key_algorithm == "RSA_2048"
    error_message = "Request exactly one OIAP domain using RSA and DNS validation."
  }
  assert {
    condition     = aws_acm_certificate_validation.this.validation_record_fqdns == toset(var.validation_record_fqdns)
    error_message = "Certificate issuance must wait on the DNS module's validation record."
  }
}
