# CLI Proxy

A Python CLI that wraps the `claude` binary as a REPL and uploads project context to DynamoDB.

## Setup

1. Install: `pip install -e ".[dev]"`
2. Configure AWS credentials (boto3 default chain): `~/.aws/credentials` or `AWS_*` env vars.
3. Create the DynamoDB table (one-time, see "DynamoDB Setup" below).
4. Run: `cli-proxy` or `python -m cli_proxy.main`

## DynamoDB Setup

```bash
aws dynamodb create-table \
  --table-name cli-proxy-context \
  --attribute-definitions AttributeName=context_key,AttributeType=S AttributeName=uploaded_at,AttributeType=S \
  --key-schema AttributeName=context_key,KeyType=HASH AttributeName=uploaded_at,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST
```

## Configuration

| Env var | Default |
|---|---|
| `CLI_PROXY_CONTEXT_TABLE` | `cli-proxy-context` |
| `AWS_REGION` | (boto3 default) |

## CLI

| Flag | Purpose |
|---|---|
| `--resume <session_id>` | Resume an existing Claude session |
| (no flags) | Start a new session |
