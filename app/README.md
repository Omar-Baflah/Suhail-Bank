# Chatflow: setup, binding and hosting

> The Dify app "Ask Suhail Bank": its exported DSL, the Python behind each Code node, and how to run it on a fresh machine.

| File | Purpose |
| --- | --- |
| [ask_suhail_bank.yml](ask_suhail_bank.yml) | DSL exported from Studio (the submitted app), secrets excluded |
| [build.py](build.py) | Regenerates the same graph. `python -m app.build` writes `.local/unbound.yml`; add `--dataset <KB id>` for a pre-bound `.local/bound.yml` |
| [route.py](route.py), [query.py](query.py), [evidence.py](evidence.py), [verify_answer.py](verify_answer.py), [render.py](render.py), [input_guard.py](input_guard.py) | Code nodes: routing, Arabic query expansion, evidence gate, answer verifier, bilingual templates, input guard |
| [prompts/](prompts) | The two LLM prompts: intent extraction and policy answer |

> [!NOTE]
> Dify encrypts knowledge base IDs per workspace, so the export leaves the KB empty. After import, open the **Bank policies** node and select your knowledge base.

## Why self-hosted Dify

- Qwen runs locally in Ollama. Dify Cloud can't reach it.
- Documents and questions never leave the machine.
- Free Dify Cloud is limited (200 message credits) and may not allow local plugin debugging.

## Setup on a fresh machine

Tested with Docker Desktop, Compose 5.5.1 and Dify 1.21.0, from the repository root.

> [!IMPORTANT]
> Before trusting the plugin signer, check [plugin/suhail.pub](../plugin/suhail.pub)

### 1. Start Dify

```powershell
git -c core.autocrlf=false clone --depth 1 --branch 1.21.0 `
  --filter=blob:none --sparse https://github.com/langgenius/dify.git .local/dify

git -C .local/dify sparse-checkout set docker

.dify-venv/Scripts/python.exe scripts/setup_dify.py

if ($LASTEXITCODE -ne 0) { throw "Check local configuration" }

Push-Location .local/dify/docker
docker compose -p suhail up -d
docker compose -p suhail ps
Pop-Location
```

[`scripts/setup_dify.py`](../scripts/setup_dify.py) generates local secrets once and checks that every port binds to 127.0.0.1 only (8080 web, 8443 reserved, 5003 plugin debug). Signature verification stays on, with this project's public key mounted read-only. Plugin installs get 900 seconds for downloads. Keep `.local/` private.

### 2. Models

1. Create the admin account at http://127.0.0.1:8080/install.
2. Install the official **Ollama** provider from the marketplace.
3. Add `qwen2.5:14b`: chat mode, 4,096 context, 350 output tokens, base URL `http://host.docker.internal:11434`. In the app nodes it runs at temperature 0 with JSON output.
4. Add `nomic-embed-text` as the embedding model (768 dimensions).

> [!WARNING]
> Never expose Ollama publicly. If Docker cannot reach a loopback-only Ollama, use a private, authenticated bridge instead.

### 3. Knowledge base

Create an empty, private KB (General mode, High Quality indexing, full-text search, top 5, no reranker, no score threshold), then follow [the KB runbook](../docs/rag.md#upload-to-dify). The importer verifies all 53 sections against their checksums. If Dify changes the whitespace, the check fails closed: compare the retrieved text with the approved source before changing anything. Keep the seven original filenames.

### 4. Plugin and Chatflow

1. Develop with the debugging plugin ([root README](../README.md#running-in-debug-mode)), then install the signed `.difypkg` for release.
2. In Studio, import the DSL. If missing dependencies block the import, install the providers first.
3. Bind both LLM nodes, the knowledge base and the four tool nodes. Select the debugging provider while developing and the installed one for release.
4. In a trace, check that each tool's `payload` parameter receives the Route node payload, the tool output is JSON, and `conversation.last_request` is a string.

### 5. Test, publish and export

1. Preview data, document and combined questions. Test a bare-quarter follow-up ("and Q4?") in a new session and in the same one. Inspect the Studio traces.
2. Confirm that no keys, dataset credentials or raw customer records appear in answers.
3. Publish. Create an app API key (separate from the KB key and the plugin debug key) and run the [evaluation](../README.md#evaluation).
4. Export through Studio, check the export for secrets, clear the KB ID, and save it as `app/ask_suhail_bank.yml`.
5. Stop the debug process and remove its port mapping before public operation.

## Public access

The reviewers need a link reachable from the internet. Expose **only** the published web app:

- A dedicated HTTPS hostname with a trusted certificate, behind an allowlisting reverse proxy or tunnel.
- Allow only the web app, its static assets and the web-app API endpoints it calls (check the browser network trace). Limit body size, rate and concurrency, and support streaming responses.
- Deny everything else by default: console, setup, service API, dataset API, plugin debug and administration. Databases, Ollama and the plugin daemon stay private.
- Change the admin password to a strong one first. Never share the Studio URL or any API key.

> [!TIP]
> Before sharing, check from another network (for example a phone on mobile data) that the link answers questions and shows citations, and that the console, other apps and Ollama are unreachable. Keep the PC on, with Docker and Ollama running, until the reviewers confirm the evaluation is complete.
