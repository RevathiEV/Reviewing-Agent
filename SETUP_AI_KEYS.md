# Configure AURA's AI provider

## Free local model with Ollama

This Mac is Apple Silicon. AURA can send its existing OpenAI-compatible requests to Ollama running locally, so code and prompts stay on this computer. Ollama's OpenAI-compatible interface uses `http://localhost:11434/v1`; it does not require an API key. Qwen 2.5 Coder 7B downloads about 4.7 GB. [Ollama for macOS](https://ollama.com/download/mac) · [Ollama OpenAI compatibility](https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx) · [model details](https://ollama.com/library/qwen2.5-coder:7b)

1. Download and install Ollama for macOS, then open the Ollama app.
2. In Terminal, download and start the local code model:

   ```bash
   ollama run qwen2.5-coder:7b
   ```

   Wait for the model download to finish. You can type `/bye` after the first response; Ollama stays available in the background.
3. AURA's `backend/.env` is configured for local Ollama. It uses `http://localhost:11434/v1` and the `qwen2.5-coder:7b` model. Restart AURA's backend after Ollama and the model are ready.
4. Check [http://localhost:8000/api/v1/models/current](http://localhost:8000/api/v1/models/current); it should report `openai_is_local: true`. Test generation and AI review then run locally without OpenAI API credits.

The local model uses your Mac's memory and will be less capable or slower than large hosted models. Repository reviews may be constrained by the model's context length. Ollama and its models are free to run locally; downloading requires an internet connection and disk space.

## 1. Create a key

1. Sign in to the [OpenAI API Platform](https://platform.openai.com/).
2. Open [API keys](https://platform.openai.com/api-keys), select the project you want AURA to use, and choose **Create new secret key**.
3. Copy the key when it appears and keep it private. OpenAI shows the full secret only when it is created; if you lose it, create a replacement key. See [OpenAI's API key guide](https://help.openai.com/en/articles/4936850-where-do-i-find-my-openai-api-key).
4. Check that API billing is enabled for the organization that owns the project. API usage is billed separately from ChatGPT subscriptions; see [OpenAI billing guidance](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform).

## 2. Add it to this local project

1. In the project folder, open `backend/.env.example`.
2. Create a new file named `backend/.env` beside it. (The `.env` file is ignored by Git.)
3. Put these lines in `backend/.env`, replacing the value with your key:

   ```env
   OPENAI_API_KEY=put_your_key_here
   OPENAI_MODEL=gpt-5.6
   PREFERRED_AI_PROVIDER=openai
   ```

4. Save the file. Do not put the key in `frontend/`, source code, screenshots, or chat. To switch from local Ollama back to OpenAI, blank `OPENAI_BASE_URL`, put your API key in `OPENAI_API_KEY`, and set `OPENAI_MODEL=gpt-5.6`.
5. Restart the backend in Terminal: press **Ctrl+C**, then run:

   ```bash
   cd "$HOME/Desktop/Review Agent/backend"
   .venv/bin/python main.py
   ```

## 3. Confirm it is loaded

Open [http://localhost:8000/api/v1/models/current](http://localhost:8000/api/v1/models/current). The response should include `"openai_available": true` and `"openai_model": "gpt-5.6"`.

Then open AURA at [http://localhost:3000](http://localhost:3000). The AI model selector should show GPT-5.6. Try **Review** on a small code sample first. Test generation makes a paid API request, and repository review can make multiple requests. Review your API project's usage and spend controls before scanning a large repository.

## If AURA says `credit_balance_exhausted`

The key loaded, but the API organization has no spendable credits. ChatGPT Plus/Pro billing does not add API credits. In the API Platform, open the [organization billing overview](https://platform.openai.com/settings/organization/billing/), select **Add payment details** if prompted, then buy credits (minimum $5; the displayed default may be $10). **Use auto-reload** is on by default during prepaid setup; turn it off before confirming if you only want a one-time purchase. Make sure you are funding the same API organization used by the project/key. Wait a few minutes for the balance to update, then retry in AURA. OpenAI documents these steps and the `credit_balance_exhausted` error in its [prepaid billing guide](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing).

## Optional: GitHub API token

If AURA reports a GitHub API rate limit while reading a connected repository, create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new). Limit **Repository access** to `RevathiEV/revathi-portfolio` (or the specific repository you want AURA to read), and grant **Contents: read-only**. Save it in the same local `backend/.env` file:

```env
GITHUB_TOKEN=put_your_github_token_here
```

Restart the backend afterward. AURA uses this token only to read repository contents; do not grant write access. GitHub's [token guide](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) explains fine-grained token setup.

If `openai_available` is false, check that the filename is exactly `backend/.env`, that the key line has no quotes or extra spaces, and that you restarted the backend.

## Key safety

Never commit or share `backend/.env`. If a key is exposed, revoke it in the API Platform and create a new one. API keys must stay on the backend; browser-side code must never receive them.
