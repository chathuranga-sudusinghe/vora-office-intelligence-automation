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
variable "validated_certificate_arn" {
  type = string
}

# Exact live inventory of E34DYZI9KL86U2, inspected 2026-09-16.
# Existing S3 bucket, OAC, cache policies and ALB remain external references.
resource "aws_cloudfront_distribution" "this" {
  aliases             = [var.domain_name]
  enabled             = true
  is_ipv6_enabled     = true
  default_root_object = "index.html"
  comment             = "OIAP frontend CloudFront distribution"
  price_class         = "PriceClass_All"
  http_version        = "http2"
  staging             = false
  web_acl_id          = ""
  wait_for_deployment = true
  tags                = { Name = "oiap-frontend" }

  origin {
    origin_id           = "oiap-backend-alb-790011943.ap-south-1.elb.amazonaws.com"
    domain_name         = "oiap-backend-alb-790011943.ap-south-1.elb.amazonaws.com"
    connection_attempts = 3
    connection_timeout  = 10
    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "http-only"
      origin_ssl_protocols     = ["SSLv3", "TLSv1", "TLSv1.1", "TLSv1.2"]
      origin_read_timeout      = 30
      origin_keepalive_timeout = 5
      ip_address_type          = "ipv4"
    }
  }

  origin {
    origin_id                = "oiap-frontend-543828674554.s3.ap-south-1.amazonaws.com-mt0xfl0lr22"
    domain_name              = "oiap-frontend-543828674554.s3.ap-south-1.amazonaws.com"
    origin_access_control_id = "EZR17VR17QRS7"
    connection_attempts      = 3
    connection_timeout       = 10
  }

  default_cache_behavior {
    target_origin_id       = "oiap-frontend-543828674554.s3.ap-south-1.amazonaws.com-mt0xfl0lr22"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    viewer_protocol_policy = "redirect-to-https"
    cache_policy_id        = "658327ea-f89d-4fab-a63d-7e88639e58f6"
    compress               = true
    smooth_streaming       = false
    trusted_signers        = []
    trusted_key_groups     = []
    grpc_config {
      enabled = false
    }
  }

  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "oiap-backend-alb-790011943.ap-south-1.elb.amazonaws.com"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "PATCH", "POST", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    viewer_protocol_policy   = "redirect-to-https"
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    origin_request_policy_id = "b689b0a8-53d0-40ab-baf2-68738e2966ac"
    compress                 = true
    smooth_streaming         = false
    trusted_signers          = []
    trusted_key_groups       = []
    grpc_config {
      enabled = false
    }
  }

  # Live distribution has no custom errors, logging, origin groups or functions.
  restrictions {
    geo_restriction {
      restriction_type = "none"
      locations        = []
    }
  }

  viewer_certificate {
    acm_certificate_arn            = var.validated_certificate_arn
    cloudfront_default_certificate = false
    ssl_support_method             = "sni-only"
    minimum_protocol_version       = "TLSv1.2_2021"
  }

  lifecycle {
    prevent_destroy = true
    postcondition {
      condition     = self.id == "E34DYZI9KL86U2" && self.domain_name == "d2d2u4ttuwfwlz.cloudfront.net"
      error_message = "Import the existing OIAP distribution; never create a replacement."
    }
  }
}

output "domain_name" {
  value = aws_cloudfront_distribution.this.domain_name
}
output "hosted_zone_id" {
  value = aws_cloudfront_distribution.this.hosted_zone_id
}
output "ipv6_enabled" {
  value = aws_cloudfront_distribution.this.is_ipv6_enabled
}
