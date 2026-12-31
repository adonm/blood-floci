#!/usr/bin/env python3
"""Multi-service Python boto3 SDK smoke test against live blood-floci (HTTP + HTTPS TLS)."""
import json
import os
import sys
import urllib3
import boto3
from botocore.config import Config

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ENDPOINT = os.environ.get("FLOCI_ENDPOINT", "http://127.0.0.1:14572")
HTTPS_ENDPOINT = ENDPOINT.replace("http://", "https://", 1)
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
CREDS = dict(aws_access_key_id="test", aws_secret_access_key="test", region_name=REGION)


def client(service: str, endpoint: str = ENDPOINT, **extra):
    return boto3.client(
        service,
        endpoint_url=endpoint,
        verify=False,
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
        **CREDS,
        **extra,
    )


def main() -> None:
    # 1. STS (HTTP + HTTPS TLS)
    ident = client("sts").get_caller_identity()
    assert ident["Account"] == "000000000000", ident
    tls_ident = client("sts", endpoint=HTTPS_ENDPOINT).get_caller_identity()
    assert tls_ident["Account"] == "000000000000", tls_ident

    # 2. S3 (HTTP + HTTPS TLS)
    s3 = client("s3")
    bkt = "smoke-py-bucket"
    s3.create_bucket(Bucket=bkt)
    s3.put_object(Bucket=bkt, Key="hello.txt", Body=b"hello-python-boto3")
    got = client("s3", endpoint=HTTPS_ENDPOINT).get_object(Bucket=bkt, Key="hello.txt")["Body"].read()
    assert got == b"hello-python-boto3", got
    s3.delete_object(Bucket=bkt, Key="hello.txt")
    s3.delete_bucket(Bucket=bkt)

    # 3. DynamoDB
    ddb = client("dynamodb")
    tbl = "smoke-py-table"
    ddb.create_table(
        TableName=tbl,
        BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
    )
    ddb.put_item(TableName=tbl, Item={"pk": {"S": "k1"}, "val": {"S": "v1"}})
    item = ddb.get_item(TableName=tbl, Key={"pk": {"S": "k1"}})["Item"]
    assert item["val"]["S"] == "v1", item
    ddb.delete_table(TableName=tbl)

    # 4. SQS + SNS
    sqs = client("sqs")
    q_url = sqs.create_queue(QueueName="smoke-py-q")["QueueUrl"]
    q_arn = sqs.get_queue_attributes(QueueUrl=q_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    sns = client("sns")
    topic_arn = sns.create_topic(Name="smoke-py-topic")["TopicArn"]
    sns.subscribe(TopicArn=topic_arn, Protocol="sqs", Endpoint=q_arn)
    sns.publish(TopicArn=topic_arn, Message="ping-from-sns")
    msgs = sqs.receive_message(QueueUrl=q_url, MaxNumberOfMessages=1).get("Messages", [])
    assert msgs and "ping-from-sns" in msgs[0]["Body"], msgs
    sns.delete_topic(TopicArn=topic_arn)
    sqs.delete_queue(QueueUrl=q_url)

    # 5. SSM + Secrets Manager + KMS
    ssm = client("ssm")
    ssm.put_parameter(Name="/smoke/py/param", Value="ok-val", Type="String", Overwrite=True)
    assert ssm.get_parameter(Name="/smoke/py/param")["Parameter"]["Value"] == "ok-val"
    ssm.delete_parameter(Name="/smoke/py/param")

    sm = client("secretsmanager")
    sm.create_secret(Name="smoke-py-secret", SecretString=json.dumps({"k": "secret"}))
    assert "secret" in sm.get_secret_value(SecretId="smoke-py-secret")["SecretString"]
    sm.delete_secret(SecretId="smoke-py-secret", ForceDeleteWithoutRecovery=True)

    kms = client("kms")
    key_id = kms.create_key(Description="smoke-py")["KeyMetadata"]["KeyId"]
    ct = kms.encrypt(KeyId=key_id, Plaintext=b"classified")["CiphertextBlob"]
    pt = kms.decrypt(CiphertextBlob=ct)["Plaintext"]
    assert pt == b"classified", pt

    # 6. Kinesis
    kin = client("kinesis")
    kin.create_stream(StreamName="smoke-py-stream", ShardCount=1)
    kin.put_record(StreamName="smoke-py-stream", PartitionKey="pk1", Data=b"kin-payload")
    shards = kin.describe_stream(StreamName="smoke-py-stream")["StreamDescription"]["Shards"]
    it = kin.get_shard_iterator(
        StreamName="smoke-py-stream", ShardId=shards[0]["ShardId"], ShardIteratorType="TRIM_HORIZON"
    )["ShardIterator"]
    recs = kin.get_records(ShardIterator=it)["Records"]
    assert recs and recs[0]["Data"] == b"kin-payload", recs
    kin.delete_stream(StreamName="smoke-py-stream")

    print("PASS python-boto3 smoke (STS, S3, DynamoDB, SQS, SNS, SSM, SecretsManager, KMS, Kinesis, TLS)")


if __name__ == "__main__":
    main()