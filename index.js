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

      const downloaderResponse = await fetch(env.DOWNLOADER_ENDPOINT, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${env.API_SECRET}`
        },
        body: JSON.stringify({ url: youtubeUrl })
      });

      if (!downloaderResponse.ok) {
        throw new Error(`Downloader failed: ${downloaderResponse.status}`);
      }

      return new Response("Queued successfully", { status: 200 });
    } catch (err) {
      return new Response(`Error: ${err.message}`, { status: 500 });
    }
  }
};
