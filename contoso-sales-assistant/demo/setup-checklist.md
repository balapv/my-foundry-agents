# Setup checklist (recording)

This checklist prepares a machine to record the demo. It doesn't deploy anything: the agent, the
Sales Operations API and the publication already exist. See [`../docs/publishing.md`](../docs/publishing.md) for
how they were published.

## Once per machine

1. Install dependencies:

   ```powershell
   cd contoso-sales-assistant
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Create `.env` from `.env.example`. You need `FOUNDRY_PROJECT_ENDPOINT`,
   `FOUNDRY_MODEL_DEPLOYMENT_NAME` and `TOOLS_API_BASE_URL`. The file is git-ignored.
3. Sign in to Azure: `az login`. The scripts use `DefaultAzureCredential` and need read access to the
   Foundry project.
4. In the browser you'll record with, sign in to Microsoft Foundry and Microsoft 365 Copilot using the
   demo account.

## Before each recording session

1. Run the readiness check. It makes no model calls and never publishes:

   ```powershell
   .venv\Scripts\python.exe scripts\validate_demo.py --published --quick
   ```

2. Optionally run one live smoke test. This makes **one** model call through the agent endpoint:

   ```powershell
   .venv\Scripts\python.exe scripts\validate_demo.py --published --quick --live
   ```

3. Both commands must end with `SALES DEMO READY`.
4. Open the Copilot agent from the saved direct title link, then start a **new chat**.
5. Open the Foundry agent page, the Publish view and Traces / Monitor in separate tabs.
6. Work through [`recording-checklist.md`](recording-checklist.md).

## What must not change

The recording uses the frozen, validated baseline. The following can't change without revalidating:
the agent instructions, the version (3), the model, the hero data, the opportunity evidence, the API
semantics and the seller guidance.
Don't create a new agent version, re-publish or re-upload knowledge to fix a cosmetic issue.
