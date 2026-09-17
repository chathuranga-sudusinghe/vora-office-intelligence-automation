mock_provider "aws" {
  override_during = plan
  mock_resource "aws_cloudfront_distribution" {
    defaults = {
      id          = "E34DYZI9KL86U2"
      domain_name = "d2d2u4ttuwfwlz.cloudfront.net"
    }
  }
}
variables {
  domain_name               = "oiap.vora-technologies.com"
  validated_certificate_arn = "arn:aws:acm:us-east-1:543828674554:certificate/11111111-1111-1111-1111-111111111111"
}
run "preserve_routing_and_enable_tls" {
  command = plan
  assert {
    condition     = aws_cloudfront_distribution.this.aliases == toset([var.domain_name]) && aws_cloudfront_distribution.this.viewer_certificate[0].acm_certificate_arn == var.validated_certificate_arn && aws_cloudfront_distribution.this.viewer_certificate[0].minimum_protocol_version == "TLSv1.2_2021" && aws_cloudfront_distribution.this.viewer_certificate[0].ssl_support_method == "sni-only" && !aws_cloudfront_distribution.this.viewer_certificate[0].cloudfront_default_certificate
    error_message = "Require the exact custom domain, validated certificate and modern SNI TLS."
  }
  assert {
    condition     = length(aws_cloudfront_distribution.this.origin) == 2 && alltrue([for o in aws_cloudfront_distribution.this.origin : o.connection_attempts == 3 && o.connection_timeout == 10 && (length(o.custom_origin_config) == 0 ? o.origin_access_control_id == "EZR17VR17QRS7" && length(o.s3_origin_config) == 0 : o.custom_origin_config[0].origin_protocol_policy == "http-only" && o.custom_origin_config[0].ip_address_type == "ipv4" && o.custom_origin_config[0].origin_read_timeout == 30 && o.custom_origin_config[0].origin_keepalive_timeout == 5)])
    error_message = "Keep both existing origins, timeouts, OAC and HTTP ALB connection."
  }
  assert {
    condition     = aws_cloudfront_distribution.this.default_cache_behavior[0].target_origin_id == "oiap-frontend-543828674554.s3.ap-south-1.amazonaws.com-mt0xfl0lr22" && aws_cloudfront_distribution.this.default_cache_behavior[0].cache_policy_id == "658327ea-f89d-4fab-a63d-7e88639e58f6" && aws_cloudfront_distribution.this.default_cache_behavior[0].allowed_methods == toset(["GET", "HEAD"]) && aws_cloudfront_distribution.this.default_cache_behavior[0].viewer_protocol_policy == "redirect-to-https"
    error_message = "Preserve the default S3 behavior and caching policy."
  }
  assert {
    condition     = length(aws_cloudfront_distribution.this.ordered_cache_behavior) == 1 && aws_cloudfront_distribution.this.ordered_cache_behavior[0].path_pattern == "/api/*" && aws_cloudfront_distribution.this.ordered_cache_behavior[0].target_origin_id == "oiap-backend-alb-790011943.ap-south-1.elb.amazonaws.com" && aws_cloudfront_distribution.this.ordered_cache_behavior[0].cache_policy_id == "4135ea2d-6df8-44a3-9df3-4b5a84be39ad" && aws_cloudfront_distribution.this.ordered_cache_behavior[0].origin_request_policy_id == "b689b0a8-53d0-40ab-baf2-68738e2966ac" && aws_cloudfront_distribution.this.ordered_cache_behavior[0].allowed_methods == toset(["GET", "HEAD", "OPTIONS", "PUT", "PATCH", "POST", "DELETE"]) && aws_cloudfront_distribution.this.ordered_cache_behavior[0].viewer_protocol_policy == "redirect-to-https"
    error_message = "Preserve API routing, all methods and both existing API policies."
  }
  assert {
    condition     = aws_cloudfront_distribution.this.is_ipv6_enabled && aws_cloudfront_distribution.this.http_version == "http2" && aws_cloudfront_distribution.this.default_root_object == "index.html" && length(aws_cloudfront_distribution.this.custom_error_response) == 0 && length(aws_cloudfront_distribution.this.logging_config) == 0 && length(aws_cloudfront_distribution.this.origin_group) == 0 && aws_cloudfront_distribution.this.restrictions[0].geo_restriction[0].restriction_type == "none"
    error_message = "Preserve distribution protocols, default document and absent optional behaviors."
  }
}
