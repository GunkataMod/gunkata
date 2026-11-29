// Publishing an accepted submission in the hybrid layout: the level folder is proposed to the
// index repository as a pull request. Merging it runs that repository's workflow, which runs
// "tools/share_level.py validate --strict" (including "gunkata inspect") again and publishes
// the site. The level is listed here once the next index sync finds it there.
//
// Needs a fine-grained token limited to the index repository with Contents and Pull requests
// read/write. Written against the GitHub REST API and exercised only against a stand-in for
// fetch (test/adapters.test.js). It has not been run against GitHub.
import { levelFromManifest } from '../levels.js';

export class GitHubPublisher {
  /**
   * @param {{store: object, github: {token: string, repository: string, branch: string, folder: string},
   *          fetch?: typeof fetch}} options
   */
  constructor({ store, github, fetch: fetcher = fetch }) {
    this.store = store;
    this.github = github;
    this.fetch = fetcher;
  }

  async #call(method, path, body) {
    const response = await this.fetch(`https://api.github.com/repos/${this.github.repository}${path}`, {
      method,
      headers: { authorization: `Bearer ${this.github.token}`, accept: 'application/vnd.github+json',
        'x-github-api-version': '2022-11-28', 'user-agent': 'gunkata-server',
        ...(body ? { 'content-type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (response.status === 404 && method === 'GET') return null;
    if (!response.ok) throw new Error(`GitHub answered ${response.status} to ${method} ${path}`);
    return response.json();
  }

  async publish({ manifest, files, now, submissionId }) {
    const { branch, folder } = this.github;
    const slug = manifest.slug;
    const root = folder ? `${folder}/${slug}` : slug;
    const head = await this.#call('GET', `/git/ref/heads/${branch}`);
    if (!head) throw new Error(`the index repository has no branch ${branch}`);
    const parent = head.object.sha;
    const commit = await this.#call('GET', `/git/commits/${parent}`);
    const tree = [];
    for (const [name, data] of files) {
      const blob = await this.#call('POST', '/git/blobs', { content: data.toString('base64'), encoding: 'base64' });
      tree.push({ path: `${root}/${name}`, mode: '100644', type: 'blob', sha: blob.sha });
    }
    // Replacing a level: files of the old folder that the new one does not have are removed.
    const existing = await this.#call('GET', `/contents/${root}?ref=${encodeURIComponent(branch)}`);
    for (const item of Array.isArray(existing) ? existing : []) {
      if (item.type === 'file' && !files.has(item.name)) {
        tree.push({ path: `${root}/${item.name}`, mode: '100644', type: 'blob', sha: null });
      }
    }
    const made = await this.#call('POST', '/git/trees', { base_tree: commit.tree.sha, tree });
    const verb = Array.isArray(existing) ? 'Update' : 'Add';
    const next = await this.#call('POST', '/git/commits', {
      message: `${verb} level ${slug}`, tree: made.sha, parents: [parent] });
    const name = `submission/${slug}-${submissionId.slice(0, 8)}`;
    await this.#call('POST', '/git/refs', { ref: `refs/heads/${name}`, sha: next.sha });
    const pull = await this.#call('POST', '/pulls', {
      title: `${verb} level: ${manifest.title}`.slice(0, 200), head: name, base: branch,
      body: `Accepted through the Gunkata server (submission ${submissionId}).\n\n`
        + 'The files passed the server\'s checks. This repository\'s workflow checks them again before the site is published.',
    });
    // A new level waits unlisted until the index has it. One that is already listed stays as it is
    // until the sync brings the replacement.
    if (!(await this.store.getLevel(slug))) {
      await this.store.upsertLevel({ ...levelFromManifest(manifest, 'static'), status: 'unlisted',
        publish_ref: pull.html_url }, now);
    }
    return { listed: false, ref: pull.html_url };
  }
}
