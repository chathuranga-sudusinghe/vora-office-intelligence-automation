mock_resource "aws_acm_certificate" {
  defaults = {
    arn = "arn:aws:acm:us-east-1:543828674554:certificate/11111111-1111-1111-1111-111111111111"
    domain_validation_options = [{
      domain_name           = "oiap.vora-technologies.com"
      resource_record_name  = "_test.oiap.vora-technologies.com."
      resource_record_type  = "CNAME"
      resource_record_value = "_test.acm-validations.aws."
    }]
  }
}
mock_resource "aws_cloudfront_distribution" {
  defaults = {
    id             = "E34DYZI9KL86U2"
    domain_name    = "d2d2u4ttuwfwlz.cloudfront.net"
    hosted_zone_id = "Z2FDTNDATAQYW2"
  }
}
mock_data "aws_route53_zone" {
  defaults = {
    zone_id      = "Z1007792W7LBWTJZI5W3"
    name         = "vora-technologies.com."
    private_zone = false
  }
}
