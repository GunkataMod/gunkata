// Everything the server reads from its environment, in one place. docs/server.md lists the variables.
import { createHash } from 'node:crypto';

const flag = (value, fallback = false) => (value === undefined || value === '' ? fallback
  : ['1', 'true', 'yes', 'on'].includes(String(value).toLowerCase()));
const number = (value, fallback) => (Number.isFinite(Number(value)) && value !== undefined && value !== ''
  ? Number(value) : fallback);
const trimSlash = (value) => (value || '').replace(/\/+$/, '');

/** [limit, window in seconds] for each counter. RATE_LIMITS (JSON) overrides single entries. */
export const DEFAULT_RATE_LIMITS = Object.freeze({
  rating_install: [30, 3600],          // rating writes by one installation
  rating_ip: [60, 3600],               // rating writes from one address
  rating_new_installs_ip: [10, 86400], // installations rating for the first time from one address
  review_install: [5, 86400],
  review_ip: [20, 86400],
  submission_install: [3, 86400],
  submission_ip: [5, 86400],
  submission_global: [50, 86400],      // every submitter together: bounds storage and review work
  download_ip: [120, 3600],
  status_ip: [120, 3600],
  read_ip: [600, 600],                 // uncached reads that carry an installation id
  maintainer_failures_ip: [10, 900],   // wrong maintainer tokens
});

/**
 * @param {Record<string, string|undefined>} env
 */
export function loadConfig(env = process.env) {
  let rateLimits = { ...DEFAULT_RATE_LIMITS };
  if (env.RATE_LIMITS) {
    const given = JSON.parse(env.RATE_LIMITS);
    for (const [name, pair] of Object.entries(given)) {
      if (!(name in rateLimits) || !Array.isArray(pair) || pair.length !== 2 || !pair.every(Number.isInteger)) {
        throw new Error(`RATE_LIMITS.${name} must be [limit, seconds] for a known counter`);
      }
      rateLimits[name] = pair;
    }
  }
  const production = env.VERCEL_ENV === 'production' || env.NODE_ENV === 'production';
  const hashSecret = env.HASH_SECRET || '';
  if (production && hashSecret.length < 32) throw new Error('HASH_SECRET must be set to at least 32 characters');
  const tokenHashes = (env.MAINTAINER_TOKEN_SHA256 || '').split(',').map((item) => item.trim().toLowerCase())
    .filter(Boolean);
  for (const hash of tokenHashes) {
    if (!/^[0-9a-f]{64}$/.test(hash)) throw new Error('MAINTAINER_TOKEN_SHA256 must be SHA-256 digests in hexadecimal');
  }
  const filesMode = env.FILES_MODE || 'store';
  if (!['store', 'static'].includes(filesMode)) throw new Error('FILES_MODE must be "store" or "static"');
  const staticBaseUrl = trimSlash(env.STATIC_BASE_URL);
  if (filesMode === 'static' && !/^https:\/\//.test(staticBaseUrl)) {
    throw new Error('FILES_MODE=static needs STATIC_BASE_URL, the https address of the published level folders');
  }
  return {
    production,
    /** Public address of this server, without a trailing slash. Empty: taken from each request. */
    publicBaseUrl: trimSlash(env.PUBLIC_BASE_URL),
    /** 'static': level files are served by the index repository's site. 'store': by this server. */
    filesMode,
    staticBaseUrl,
    hashSecret: hashSecret || 'development-only-secret-not-for-production',
    maintainerTokenHashes: tokenHashes,
    /** Kill switches. Set and redeploy; they override the settings the maintainer can change at run time. */
    disableUploads: flag(env.DISABLE_UPLOADS),
    disableReviews: flag(env.DISABLE_REVIEWS),
    disableRatings: flag(env.DISABLE_RATINGS),
    /** Hosting audio a submitter declares the right to share. Off unless set. */
    allowClearedAudio: flag(env.ALLOW_CLEARED_AUDIO),
    requireSource: flag(env.REQUIRE_SOURCE, true),
    maxSubmissionBytes: number(env.MAX_SUBMISSION_BYTES, 4_000_000),
    maxPendingSubmissions: number(env.MAX_PENDING_SUBMISSIONS, 200),
    minAppVersion: env.MIN_APP_VERSION || '0.0.0',
    motd: env.MOTD || '',
    /** Whether the address in x-real-ip / x-forwarded-for is set by the platform and can be believed. */
    trustProxy: flag(env.TRUST_PROXY, Boolean(env.VERCEL)),
    rateLimits,
    github: env.GITHUB_TOKEN && env.GITHUB_REPOSITORY ? {
      token: env.GITHUB_TOKEN,
      repository: env.GITHUB_REPOSITORY,
      branch: env.GITHUB_BRANCH || 'main',
      folder: trimSlash(env.GITHUB_LEVELS_FOLDER ?? 'levels'),
    } : null,
  };
}

export const sha256Hex = (text) => createHash('sha256').update(text).digest('hex');
