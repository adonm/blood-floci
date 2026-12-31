terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

variable "endpoint_url" {
  type    = string
  default = "http://127.0.0.1:14570"
}

variable "lambda_zip_path" {
  type    = string
  default = "lambda_payload.zip"
}

provider "aws" {
  region                      = "us-east-1"
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    apigateway     = var.endpoint_url
    apigatewayv2   = var.endpoint_url
    cloudformation = var.endpoint_url
    cloudwatch     = var.endpoint_url
    dynamodb       = var.endpoint_url
    events         = var.endpoint_url
    iam            = var.endpoint_url
    lambda         = var.endpoint_url
    rds            = var.endpoint_url
    s3             = var.endpoint_url
    sns            = var.endpoint_url
    sqs            = var.endpoint_url
    ssm            = var.endpoint_url
    sts            = var.endpoint_url
  }
}

# 1. IAM Role + Inline Policy
resource "aws_iam_role" "app_lambda" {
  name = "floci-tf-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "app_lambda_policy" {
  name = "floci-tf-lambda-inline"
  role = aws_iam_role.app_lambda.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action   = ["s3:*", "dynamodb:*", "sqs:*", "logs:*"]
      Effect   = "Allow"
      Resource = "*"
    }]
  })
}

# 2. S3 Bucket + Object
resource "aws_s3_bucket" "artifacts" {
  bucket        = "floci-tf-artifacts-bucket"
  force_destroy = true
}

resource "aws_s3_object" "readme" {
  bucket  = aws_s3_bucket.artifacts.id
  key     = "config/hello.json"
  content = jsonencode({ source = "terraform", emulator = "blood-floci" })
}

# 3. DynamoDB Table + Item
resource "aws_dynamodb_table" "orders" {
  name         = "floci-tf-orders"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "orderId"

  attribute {
    name = "orderId"
    type = "S"
  }
}

resource "aws_dynamodb_table_item" "seed_order" {
  table_name = aws_dynamodb_table.orders.name
  hash_key   = aws_dynamodb_table.orders.hash_key
  item = jsonencode({
    orderId = { S = "ord-001" }
    status  = { S = "CONFIRMED" }
  })
}

# 4. SQS Queue
resource "aws_sqs_queue" "events_q" {
  name = "floci-tf-events-queue"
}

# 5. SNS Topic + SQS Subscription
resource "aws_sns_topic" "order_events" {
  name = "floci-tf-order-events"
}

resource "aws_sns_topic_subscription" "orders_to_sqs" {
  topic_arn = aws_sns_topic.order_events.arn
  protocol  = "sqs"
  endpoint  = aws_sqs_queue.events_q.arn
}

# 6. EventBridge Rule + SQS Target
resource "aws_cloudwatch_event_rule" "order_rule" {
  name        = "floci-tf-order-rule"
  description = "Route order events to SQS"
  event_pattern = jsonencode({
    source = ["floci.orders"]
  })
}

resource "aws_cloudwatch_event_target" "order_rule_target" {
  rule      = aws_cloudwatch_event_rule.order_rule.name
  target_id = "send-to-sqs"
  arn       = aws_sqs_queue.events_q.arn
}

# 7. Lambda Function
resource "aws_lambda_function" "hello" {
  function_name = "floci-tf-hello"
  role          = aws_iam_role.app_lambda.arn
  runtime       = "nodejs22.x"
  handler       = "index.handler"
  filename      = var.lambda_zip_path

  environment {
    variables = {
      ORDERS_TABLE = aws_dynamodb_table.orders.name
      BUCKET_NAME  = aws_s3_bucket.artifacts.bucket
    }
  }
}

# 8. API Gateway v2 HTTP API -> Lambda Proxy
resource "aws_apigatewayv2_api" "http_api" {
  name          = "floci-tf-http-api"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "hello_integ" {
  api_id                 = aws_apigatewayv2_api.http_api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.hello.arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "hello_route" {
  api_id    = aws_apigatewayv2_api.http_api.id
  route_key = "GET /hello"
  target    = "integrations/${aws_apigatewayv2_integration.hello_integ.id}"
}

resource "aws_apigatewayv2_stage" "prod" {
  api_id      = aws_apigatewayv2_api.http_api.id
  name        = "prod"
  auto_deploy = true
}

# 9. RDS PostgreSQL Instance (embedded bsqlite backend)
resource "aws_db_instance" "app_db" {
  identifier          = "floci-tf-pg"
  engine              = "postgres"
  engine_version      = "17.2"
  instance_class      = "db.t3.micro"
  allocated_storage   = 20
  db_name             = "appdb"
  username            = "appuser"
  password            = "SuperSecretPass123!"
  skip_final_snapshot = true
}

# 10. CloudFormation Stack
resource "aws_cloudformation_stack" "config_stack" {
  name = "floci-tf-config-stack"
  template_body = jsonencode({
    AWSTemplateFormatVersion = "2010-09-09"
    Resources = {
      AppParam = {
        Type = "AWS::SSM::Parameter"
        Properties = {
          Name  = "/floci/tf/cfn-check"
          Type  = "String"
          Value = "provisioned-via-tf-and-cfn"
        }
      }
    }
    Outputs = {
      ParamName = {
        Value = { Ref = "AppParam" }
      }
    }
  })
}

output "bucket_name" { value = aws_s3_bucket.artifacts.bucket }
output "table_name" { value = aws_dynamodb_table.orders.name }
output "queue_url" { value = aws_sqs_queue.events_q.url }
output "topic_arn" { value = aws_sns_topic.order_events.arn }
output "lambda_name" { value = aws_lambda_function.hello.function_name }
output "api_id" { value = aws_apigatewayv2_api.http_api.id }
output "db_identifier" { value = aws_db_instance.app_db.identifier }
output "cfn_stack_id" { value = aws_cloudformation_stack.config_stack.id }