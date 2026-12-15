# Chatflow binding and deployment

[suhail-export.yml](suhail-export.yml) is the Studio export with secrets excluded. Rebind its workspace-specific KB reference after import. [suhail.yml](suhail.yml) is the generated portable graph.

## Hosting decision

Select self-hosted Dify for private Ollama access. [Cloud pricing](https://www.dify.ai/pricing) displayed 5 Sandbox apps, 200 message credits, 50 documents, 50 MB and 10 knowledge requests per minute at review, with a notice of a December 17 change. Seven documents fit. Cloud cannot reach this machine's localhost. An authenticated relay with maintained availability would be necessary. Free Cloud eligibility for local plugin upload and debugging remains unconfirmed. No account or public endpoint was provisioned.

## Local setup and release gates

Local configuration used Docker Desktop, Compose 5.5.1 and Dify 1.21.0. Start from the repository root on a fresh host.

1. Review plugin/suhail.pub before trusting this signer (SHA256 677e59444f42fadbad7eef960e291237099a5839255073dd5e2de2180694ecc6).

```powershell
git -c core.autocrlf=false clone --depth 1 --branch 1.21.0 --filter=blob:none --sparse https://github.com/langgenius/dify.git .local/dify
git -C .local/dify sparse-checkout set docker
.dify-venv/Scripts/python.exe scripts/setup_dify.py
if ($LASTEXITCODE -ne 0) { throw "Check local configuration" }
Push-Location .local/dify/docker
docker compose -p suhail up -d
docker compose -p suhail ps
Pop-Location
```

2. The helper generates local secrets once and checks the rendered port bindings without printing credentials. Keep the debug port numeric in .env and bind via the override. Plugin initialization allows 900 seconds for downloads. Port 8443 is reserved, TLS is disabled locally. Signature verification stays enabled with an additional read-only public key. Keep .local private.
3. Finish local initialization at http://127.0.0.1:8080/install. Install the official Ollama provider. Test private connectivity from the plugin runtime to the host via host.docker.internal:11434. A loopback-only listener may be unreachable from Docker. In that case provision a private, authenticated, network-restricted bridge compatible with the provider before proceeding. Never bind a public Ollama listener. Use qwen2.5:14b, chat mode, temperature 0, 4096 context. Verify JSON mode and output limit in the provider UI. The rehearsal uses 350 generated tokens. Configure nomic-embed-text as a separate embedding model, 768 dimensions, for high-quality indexing.
4. Create an empty private knowledge base. Follow [the KB runbook](../docs/rag.md). Use General mode, full-text retrieval, top five, no reranker and no score cutoff to start. Verify all 53 segments through the importer. If Dify alters whitespace, the passage hash gate will fail closed. Compare the retrieved text with the approved source before changing normalization. Keep the seven original filenames.
5. Follow the root debug steps before installing the packaged build. In Studio import the YAML, bind both LLM nodes, the knowledge dataset and four tool nodes. If missing dependencies block import, install the providers first. Re-select the debugging provider while developing and the installed provider for release. Check the string parameter payload receives the Route node payload, tool text is JSON, and conversation.last_request is a string. The generator accepts an optional dataset UUID via `python -m app.build --dataset <UUID>` and writes .local/bound.yml. Prefer UI rebinding where IDs are workspace-specific.
6. Preview data, document and mixed requests. Test a second session with a bare quarter, then change quarter within the original session. Inspect Studio traces. Confirm that private keys, dataset credentials and raw customer records do not appear in answers. Export the bound app through Studio, inspect the export for secrets, import to a clean workspace, rebind dependencies and verify parity. Keep the actual export separately as app/suhail-export.yml.
7. Use the published app API locally for evaluation before sharing. An app API key is distinct from the Knowledge key and plugin debug key. Stop the debug process and remove its port mapping before public operation.

## External access, pending authorization

Use a dedicated HTTPS hostname with a trusted certificate and an allowlisting reverse proxy. Route only the published web app, its required static assets and the specific web-app endpoints identified by the browser network trace. Restrict requests to this app's token, limit body size, rate and concurrency, and support streaming responses. Default deny all other paths, including console, setup, service API, dataset API, debug and administration. Keep databases, model provider, plugin daemon and origin private. Use a reviewer access gate if agreed. Never share the Studio URL or service key.

Before sharing, verify from a separate network that the published URL answers questions, citations render, administration and other apps are inaccessible, and raw inference is unreachable. Keep the host powered, monitor availability and restart behavior through the hiring team's confirmation. No uptime guarantee exists until this is deployed and monitored.
