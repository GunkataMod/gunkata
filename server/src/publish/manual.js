// Publishing in the hybrid layout when no GitHub token is configured: the maintainer adds the
// level folder to the index repository by hand (download the bundle, unpack it under levels/,
// open a pull request) and then accepts the submission here. Accepting records the decision;
// the level is listed once the next index sync finds it in the published index.
import { levelFromManifest } from '../levels.js';

export class ManualPublisher {
  constructor({ store }) {
    this.store = store;
  }

  async publish({ manifest, now }) {
    if (!(await this.store.getLevel(manifest.slug))) {
      await this.store.upsertLevel({ ...levelFromManifest(manifest, 'static'), status: 'unlisted' }, now);
    }
    return { listed: false, ref: null };
  }
}
