import type { ResearchProject } from "./types";

const BASE = "http://127.0.0.1:8000";

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async createProject(topic: string, num_papers: number): Promise<ResearchProject> {
    return json(
      await fetch(`${BASE}/projects`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, num_papers }),
      })
    );
  },

  async getProject(id: string): Promise<ResearchProject> {
    return json(await fetch(`${BASE}/projects/${id}`));
  },

  async advance(id: string): Promise<ResearchProject> {
    return json(
      await fetch(`${BASE}/projects/${id}/advance`, { method: "POST" })
    );
  },

  async checkpoint(
    id: string,
    action: string,
    selected_index?: number
  ): Promise<ResearchProject> {
    return json(
      await fetch(`${BASE}/projects/${id}/checkpoint`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, selected_index: selected_index ?? null }),
      })
    );
  },
};
