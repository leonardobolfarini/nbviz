import type { NextApiRequest, NextApiResponse } from "next";

export const config = {
  api: {
    bodyParser: false,
  },
};

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  if (req.method !== "POST") {
    return res.status(405).end();
  }

  const token = req.cookies["nbviz.token"];

  if (!token) {
    return res.status(401).json({ message: "Not authenticated." });
  }

  const contentType = req.headers["content-type"];
  const contentLength = req.headers["content-length"];
  const startedAt = performance.now();
  let title = "";
  try {
    const header = req.headers["x-nbviz-title"];
    if (typeof header === "string") title = decodeURIComponent(header).slice(0, 128);
  } catch {
    // Invalid metadata must not prevent the actual upload.
  }
  const titleField = JSON.stringify(title);

  try {
    const response = await fetch(`${process.env.INTERNAL_API_URL}/process`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        ...(contentType ? { "Content-Type": contentType } : {}),
        ...(contentLength ? { "Content-Length": contentLength } : {}),
      },
      body: req as unknown as BodyInit,
      duplex: "half",
    } as RequestInit & { duplex: "half" });

    const data = await response.json().catch(() => null);
    console.info(`[TEMPO] operacao=proxy_mesclagem etapa=total status_http=${response.status} segundos=${((performance.now() - startedAt) / 1000).toFixed(6)} titulo=${titleField} bytes=${contentLength || "desconhecido"}`);
    return res.status(response.status).json(data);
  } catch (error) {
    console.error(`[TEMPO] operacao=proxy_mesclagem etapa=total status=erro segundos=${((performance.now() - startedAt) / 1000).toFixed(6)} titulo=${titleField}`);
    return res.status(502).json({ message: "Não foi possível conectar ao processamento." });
  }
}
