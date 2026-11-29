// File store on Vercel Blob, in a PRIVATE store: nothing in it has a public address, and every
// read goes through this server (pending submissions must not be reachable by guessing a URL).
//
// Credentials: a project connected to the store gets them from the platform (BLOB_READ_WRITE_TOKEN,
// or BLOB_STORE_ID with the deployment's OIDC token); the SDK reads them itself.
//
// Written against @vercel/blob 2.9 and exercised only against a stand-in for the SDK (test/adapters.test.js).
// It has not been run against a real store.
import * as blobSdk from '@vercel/blob';
import * as blobClientSdk from '@vercel/blob/client';

async function collect(stream) {
  const chunks = [];
  for await (const chunk of stream) chunks.push(Buffer.from(chunk));
  return Buffer.concat(chunks);
}

/** @implements {import('./memory.js').FileStore} */
export class VercelBlobFiles {
  /** @param {{sdk?: object, clientSdk?: object, prefix?: string}} [options] */
  constructor(options = {}) {
    this.sdk = options.sdk ?? blobSdk;
    this.clientSdk = options.clientSdk ?? blobClientSdk;
    this.prefix = options.prefix ?? '';
  }

  async put(key, data, contentType) {
    await this.sdk.put(this.prefix + key, data, { access: 'private', contentType, addRandomSuffix: false,
      allowOverwrite: true });
  }

  async get(key) {
    const found = await this.sdk.get(this.prefix + key, { access: 'private' });
    if (!found || found.statusCode !== 200 || !found.stream) return null;
    return collect(found.stream);
  }

  async delete(key) {
    await this.sdk.del(this.prefix + key);
  }

  async list(prefix) {
    const keys = [];
    let cursor;
    do {
      const page = await this.sdk.list({ prefix: this.prefix + prefix, cursor, limit: 1000 });
      for (const blob of page.blobs) keys.push(blob.pathname.slice(this.prefix.length));
      cursor = page.hasMore ? page.cursor : undefined;
    } while (cursor);
    return keys.sort();
  }

  async deletePrefix(prefix) {
    const keys = await this.list(prefix);
    if (keys.length) await this.sdk.del(keys.map((key) => this.prefix + key));
    return keys.length;
  }

  /**
   * A short-lived token with which a client uploads one file straight to the store. Needed for
   * anything over the 4.5 MB a function may receive; only the cleared-audio path uses it.
   * This needs BLOB_READ_WRITE_TOKEN; check it against the current Blob documentation before
   * ALLOW_CLEARED_AUDIO is turned on.
   */
  async directUpload(key, { maxBytes, contentTypes, validForSeconds }) {
    const token = await this.clientSdk.generateClientTokenFromReadWriteToken({
      pathname: this.prefix + key, maximumSizeInBytes: maxBytes, allowedContentTypes: contentTypes,
      validUntil: Date.now() + validForSeconds * 1000, addRandomSuffix: false, allowOverwrite: true,
    });
    return { kind: 'vercel-blob', pathname: this.prefix + key, client_token: token, access: 'private' };
  }
}
