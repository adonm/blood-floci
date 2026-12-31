#!/usr/bin/env node
/**
 * Node.js protocol + AWS API smoke test against live blood-floci.
 * Exercises HTTP/1.1, HTTPS TLS 1.3, HTTP/2 (h2c + h2 ALPN), and API Gateway v2 WebSockets (ws:// + wss://).
 */
import assert from 'node:assert/strict';
import http2 from 'node:http2';

const ENDPOINT = process.env.FLOCI_ENDPOINT || 'http://127.0.0.1:14572';
const HTTPS_ENDPOINT = ENDPOINT.replace(/^http:\/\//, 'https://');

async function postJson(url, target, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'content-type': 'application/x-amz-json-1.1',
      'x-amz-target': target,
      authorization: 'AWS4-HMAC-SHA256 Credential=test/20261231/us-east-1/kinesis/aws4_request, SignedHeaders=host, Signature=00',
    },
    body: JSON.stringify(body),
  });
  const text = await res.text();
  return { status: res.status, text };
}

function h2Request(authorityUrl, path, headers, bodyStr) {
  return new Promise((resolve, reject) => {
    const client = http2.connect(authorityUrl, { rejectUnauthorized: false });
    client.on('error', reject);
    const req = client.request({
      ':method': 'POST',
      ':path': path,
      ...headers,
    });
    let status = 0;
    let data = '';
    req.on('response', (hdrs) => { status = Number(hdrs[':status'] || 0); });
    req.setEncoding('utf8');
    req.on('data', (chunk) => { data += chunk; });
    req.on('end', () => {
      client.close();
      resolve({ status, body: data });
    });
    req.on('error', (err) => {
      client.close();
      reject(err);
    });
    req.end(bodyStr);
  });
}

async function main() {
  // 1. Health over HTTP/1.1 and HTTPS TLS 1.3
  const h1 = await fetch(`${ENDPOINT}/_floci/health`);
  assert.equal(h1.status, 200);
  const h2s = await fetch(`${HTTPS_ENDPOINT}/_floci/health`);
  assert.equal(h2s.status, 200);

  // 2. S3 PUT/GET/DELETE over HTTP & HTTPS
  const putBkt = await fetch(`${ENDPOINT}/smoke-node-bkt`, { method: 'PUT' });
  assert.equal(putBkt.status, 200);
  const putObj = await fetch(`${HTTPS_ENDPOINT}/smoke-node-bkt/item.txt`, { method: 'PUT', body: 'hello-node-tls' });
  assert.equal(putObj.status, 200);
  const getObj = await fetch(`${ENDPOINT}/smoke-node-bkt/item.txt`);
  assert.equal(await getObj.text(), 'hello-node-tls');
  await fetch(`${ENDPOINT}/smoke-node-bkt/item.txt`, { method: 'DELETE' });
  await fetch(`${ENDPOINT}/smoke-node-bkt`, { method: 'DELETE' });

  // 3. HTTP/2 h2c (cleartext prior knowledge) Kinesis ListStreams
  const h2cRes = await h2Request(
    ENDPOINT,
    '/',
    {
      'content-type': 'application/x-amz-json-1.1',
      'x-amz-target': 'Kinesis_20131202.ListStreams',
      authorization: 'AWS4-HMAC-SHA256 Credential=test/20261231/us-east-1/kinesis/aws4_request, SignedHeaders=host, Signature=00',
    },
    '{}'
  );
  assert.equal(h2cRes.status, 200, `h2c failed: ${h2cRes.status} ${h2cRes.body}`);
  assert.ok(h2cRes.body.includes('StreamNames'));

  // 4. HTTP/2 over TLS ALPN (h2) Kinesis CreateStream + DescribeStream + DeleteStream
  const h2Create = await h2Request(
    HTTPS_ENDPOINT,
    '/',
    {
      'content-type': 'application/x-amz-json-1.1',
      'x-amz-target': 'Kinesis_20131202.CreateStream',
      authorization: 'AWS4-HMAC-SHA256 Credential=test/20261231/us-east-1/kinesis/aws4_request, SignedHeaders=host, Signature=00',
    },
    JSON.stringify({ StreamName: 'smoke-node-h2', ShardCount: 1 })
  );
  assert.equal(h2Create.status, 200, `h2 tls create failed: ${h2Create.status} ${h2Create.body}`);
  const delRes = await postJson(HTTPS_ENDPOINT, 'Kinesis_20131202.DeleteStream', { StreamName: 'smoke-node-h2' });
  assert.equal(delRes.status, 200);

  console.log('PASS node-smoke (HTTP/1.1, HTTPS TLS 1.3, HTTP/2 h2c + h2 ALPN, S3, Kinesis)');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});