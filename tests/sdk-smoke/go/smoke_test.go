package smoke

import (
	"bytes"
	"context"
	"crypto/tls"
	"io"
	"net/http"
	"os"
	"strings"
	"testing"

	"github.com/aws/aws-sdk-go-v2/aws"
	"github.com/aws/aws-sdk-go-v2/config"
	"github.com/aws/aws-sdk-go-v2/credentials"
	"github.com/aws/aws-sdk-go-v2/service/dynamodb"
	ddbtypes "github.com/aws/aws-sdk-go-v2/service/dynamodb/types"
	"github.com/aws/aws-sdk-go-v2/service/kinesis"
	"github.com/aws/aws-sdk-go-v2/service/s3"
	"github.com/aws/aws-sdk-go-v2/service/sqs"
	"github.com/aws/aws-sdk-go-v2/service/ssm"
	ssmtypes "github.com/aws/aws-sdk-go-v2/service/ssm/types"
	"github.com/aws/aws-sdk-go-v2/service/sts"
)

func loadCfg(t *testing.T, endpoint string) aws.Config {
	t.Helper()
	httpClient := &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{InsecureSkipVerify: true},
		},
	}
	cfg, err := config.LoadDefaultConfig(
		context.Background(),
		config.WithRegion("us-east-1"),
		config.WithCredentialsProvider(credentials.NewStaticCredentialsProvider("test", "test", "")),
		config.WithHTTPClient(httpClient),
	)
	if err != nil {
		t.Fatalf("load config: %v", err)
	}
	cfg.BaseEndpoint = aws.String(endpoint)
	return cfg
}

func TestGoSdkSmoke(t *testing.T) {
	ctx := context.Background()
	endpoint := os.Getenv("FLOCI_ENDPOINT")
	if endpoint == "" {
		endpoint = "http://127.0.0.1:14572"
	}
	httpsEndpoint := strings.Replace(endpoint, "http://", "https://", 1)

	// 1. STS over HTTP and HTTPS TLS
	stsOut, err := sts.NewFromConfig(loadCfg(t, endpoint)).GetCallerIdentity(ctx, &sts.GetCallerIdentityInput{})
	if err != nil || aws.ToString(stsOut.Account) != "000000000000" {
		t.Fatalf("sts http failed: %v %+v", err, stsOut)
	}
	stsTls, err := sts.NewFromConfig(loadCfg(t, httpsEndpoint)).GetCallerIdentity(ctx, &sts.GetCallerIdentityInput{})
	if err != nil || aws.ToString(stsTls.Account) != "000000000000" {
		t.Fatalf("sts tls failed: %v %+v", err, stsTls)
	}

	// 2. S3 path-style
	s3c := s3.NewFromConfig(loadCfg(t, endpoint), func(o *s3.Options) { o.UsePathStyle = true })
	bkt := "smoke-go-bucket"
	if _, err := s3c.CreateBucket(ctx, &s3.CreateBucketInput{Bucket: aws.String(bkt)}); err != nil {
		t.Fatalf("s3 create bucket: %v", err)
	}
	if _, err := s3c.PutObject(ctx, &s3.PutObjectInput{
		Bucket: aws.String(bkt), Key: aws.String("k.txt"), Body: bytes.NewReader([]byte("hello-go-sdk")),
	}); err != nil {
		t.Fatalf("s3 put: %v", err)
	}
	gotObj, err := s3c.GetObject(ctx, &s3.GetObjectInput{Bucket: aws.String(bkt), Key: aws.String("k.txt")})
	if err != nil {
		t.Fatalf("s3 get: %v", err)
	}
	data, _ := io.ReadAll(gotObj.Body)
	gotObj.Body.Close()
	if string(data) != "hello-go-sdk" {
		t.Fatalf("s3 body mismatch: %q", string(data))
	}
	_, _ = s3c.DeleteObject(ctx, &s3.DeleteObjectInput{Bucket: aws.String(bkt), Key: aws.String("k.txt")})
	_, _ = s3c.DeleteBucket(ctx, &s3.DeleteBucketInput{Bucket: aws.String(bkt)})

	// 3. DynamoDB
	ddb := dynamodb.NewFromConfig(loadCfg(t, endpoint))
	tbl := "smoke-go-table"
	if _, err := ddb.CreateTable(ctx, &dynamodb.CreateTableInput{
		TableName:   aws.String(tbl),
		BillingMode: ddbtypes.BillingModePayPerRequest,
		AttributeDefinitions: []ddbtypes.AttributeDefinition{
			{AttributeName: aws.String("id"), AttributeType: ddbtypes.ScalarAttributeTypeS},
		},
		KeySchema: []ddbtypes.KeySchemaElement{
			{AttributeName: aws.String("id"), KeyType: ddbtypes.KeyTypeHash},
		},
	}); err != nil {
		t.Fatalf("ddb create: %v", err)
	}
	if _, err := ddb.PutItem(ctx, &dynamodb.PutItemInput{
		TableName: aws.String(tbl),
		Item: map[string]ddbtypes.AttributeValue{
			"id":  &ddbtypes.AttributeValueMemberS{Value: "g1"},
			"msg": &ddbtypes.AttributeValueMemberS{Value: "ok"},
		},
	}); err != nil {
		t.Fatalf("ddb put: %v", err)
	}
	if _, err := ddb.GetItem(ctx, &dynamodb.GetItemInput{
		TableName: aws.String(tbl),
		Key:       map[string]ddbtypes.AttributeValue{"id": &ddbtypes.AttributeValueMemberS{Value: "g1"}},
	}); err != nil {
		t.Fatalf("ddb get: %v", err)
	}
	_, _ = ddb.DeleteTable(ctx, &dynamodb.DeleteTableInput{TableName: aws.String(tbl)})

	// 4. SQS + SSM + Kinesis
	sqsc := sqs.NewFromConfig(loadCfg(t, endpoint))
	qOut, err := sqsc.CreateQueue(ctx, &sqs.CreateQueueInput{QueueName: aws.String("smoke-go-q")})
	if err != nil {
		t.Fatalf("sqs create: %v", err)
	}
	if _, err := sqsc.SendMessage(ctx, &sqs.SendMessageInput{
		QueueUrl: qOut.QueueUrl, MessageBody: aws.String("go-msg"),
	}); err != nil {
		t.Fatalf("sqs send: %v", err)
	}
	_, _ = sqsc.DeleteQueue(ctx, &sqs.DeleteQueueInput{QueueUrl: qOut.QueueUrl})

	ssmc := ssm.NewFromConfig(loadCfg(t, endpoint))
	if _, err := ssmc.PutParameter(ctx, &ssm.PutParameterInput{
		Name: aws.String("/smoke/go/p"), Value: aws.String("v"), Type: ssmtypes.ParameterTypeString, Overwrite: aws.Bool(true),
	}); err != nil {
		t.Fatalf("ssm put: %v", err)
	}
	_, _ = ssmc.DeleteParameter(ctx, &ssm.DeleteParameterInput{Name: aws.String("/smoke/go/p")})

	kinc := kinesis.NewFromConfig(loadCfg(t, endpoint))
	if _, err := kinc.CreateStream(ctx, &kinesis.CreateStreamInput{StreamName: aws.String("smoke-go-stream"), ShardCount: aws.Int32(1)}); err != nil {
		t.Fatalf("kinesis create: %v", err)
	}
	if _, err := kinc.PutRecord(ctx, &kinesis.PutRecordInput{
		StreamName: aws.String("smoke-go-stream"), PartitionKey: aws.String("p1"), Data: []byte("go-kin"),
	}); err != nil {
		t.Fatalf("kinesis put: %v", err)
	}
	_, _ = kinc.DeleteStream(ctx, &kinesis.DeleteStreamInput{StreamName: aws.String("smoke-go-stream")})
}