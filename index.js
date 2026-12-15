export default {
  async fetch(request, env) {
    if (request.method !== "POST") {
      return new Response("Method not allowed", { status: 405 });
    }

    try {
      const payload = await request.json();
      const fields = payload?.data?.fields || [];
      const urlField = fields.find(
        f => f.type === "INPUT_LINK" || (typeof f.value === "string" && f.value.includes("youtu"))
      );
      const youtubeUrl = urlField?.value;

      if (!youtubeUrl) {
        return new Response("No YouTube URL found", { status: 400 });
      }

      const sub = "api";
      const domain = "github.com";
      const base = "https://" + sub + "." + domain + "/repos/";
      const ghUrl = base + env.GH_OWNER + "/" + env.GH_REPO + "/actions/workflows/download.yml/dispatches";

      const ghResponse = await fetch(ghUrl, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${env.GH_TOKEN}`,
          "Accept": "application/vnd.github+json",
          "X-GitHub-Api-Version": "2022-11-28",
          "User-Agent": "Cloudflare-Worker",
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          ref: "main",
          inputs: { url: youtubeUrl }
        })
      });

      if (!ghResponse.ok) {
        const errText = await ghResponse.text();
        throw new Error(`GitHub API error (${ghResponse.status}): ${errText}`);
      }

      return new Response("Triggered GitHub Action", { status: 200 });
    } catch (err) {
      console.error(err.message);
      return new Response(`Error: ${err.message}`, { status: 500 });
    }
  }
};
