//! Where the person plays: a Quest over USB, or the Steam copy of the game on this PC (Windows). Both are driven
//! through one trait, so the window's pages and jobs do the same thing for either and differ only in their words.
use crate::adb::Adb;
use crate::device::InstalledLevel;
use crate::error::{err, Result};
use crate::install::{self, Installed, Request};
use crate::jobs::Job;
use crate::modkit::{self, Outcome};
use crate::packs::{self, PackRef};
use crate::steam;
use crate::Env;
use serde::Serialize;

/// Whether a target may be used, and if not why (the one plain sentence and what to do).
#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Eligibility {
    pub ok: bool,
    pub message: String,
    pub hint: String,
}

pub trait Target {
    /// "quest" or "steam".
    fn kind(&self) -> &'static str;
    /// Is the game there at all.
    fn detect(&self, env: &Env) -> Result<bool>;
    /// The ownership and platform check: a store copy on a Quest, a Steam-installed copy on a PC.
    fn eligibility(&self, env: &Env) -> Result<Eligibility>;
    /// Everything the Setup page shows, as JSON (`modkit::Status` or `steam::Status`).
    fn status(&self, env: &Env) -> Result<serde_json::Value>;
    fn setup(&self, env: &Env, job: &mut Job, without_missing_packs: bool) -> Result<Outcome>;
    fn restore(&self, env: &Env, job: &mut Job) -> Result<Outcome>;
    fn install_level(&self, env: &Env, request: &Request, job: &mut Job) -> Result<Installed>;
    /// Remove a level; returns the enemy packs left in the game that no installed level needs any more.
    fn remove_level(&self, env: &Env, name: &str, location: &str) -> Result<Vec<PackRef>>;
    fn list_installed(&self, env: &Env) -> Result<Vec<InstalledLevel>>;
    /// Installing a level with these packs means building the game's files again.
    fn needs_rebuild_for_packs(&self, env: &Env, packs: &[PackRef]) -> Result<bool>;
    /// Build again with only what the installed levels need ("Take them out of my game").
    fn sync_packs(&self, env: &Env, job: &mut Job) -> Result<Outcome>;
    fn packs(&self, env: &Env) -> Result<Vec<packs::Listed>>;
    fn remove_pack(&self, env: &Env, sha256: &str) -> Result<()>;
}

pub struct Quest<'a> {
    pub adb: &'a Adb,
}

impl Target for Quest<'_> {
    fn kind(&self) -> &'static str {
        "quest"
    }

    fn detect(&self, _env: &Env) -> Result<bool> {
        Ok(crate::device::game_info(self.adb)?.installed)
    }

    fn eligibility(&self, env: &Env) -> Result<Eligibility> {
        let report = crate::ownership::check(env, self.adb, crate::ownership::Purpose::Install)?;
        Ok(Eligibility { ok: report.ok, message: report.message, hint: report.reason })
    }

    fn status(&self, env: &Env) -> Result<serde_json::Value> {
        Ok(serde_json::to_value(modkit::status(env, self.adb)?).expect("serialise"))
    }

    fn setup(&self, env: &Env, job: &mut Job, without_missing_packs: bool) -> Result<Outcome> {
        modkit::patch(env, self.adb, job, without_missing_packs)
    }

    fn restore(&self, env: &Env, job: &mut Job) -> Result<Outcome> {
        modkit::restore(env, self.adb, job)
    }

    fn install_level(&self, env: &Env, request: &Request, job: &mut Job) -> Result<Installed> {
        install::install_to(env, install::Dest::Quest(self.adb), request, job)
    }

    fn remove_level(&self, env: &Env, name: &str, location: &str) -> Result<Vec<PackRef>> {
        crate::device::remove_level(self.adb, name, location)?;
        // The level is gone either way; not knowing what it leaves behind is not a failure of the removal.
        Ok(packs::after_removal(env, self.adb, name).unwrap_or_default())
    }

    fn list_installed(&self, env: &Env) -> Result<Vec<InstalledLevel>> {
        crate::device::require_game(self.adb)?;
        let mut levels = crate::device::list_levels(self.adb)?;
        packs::flag_installed(env, self.adb, &mut levels);
        crate::versions::annotate(&env.data, self.adb.serial.as_deref().unwrap_or(""), &mut levels);
        Ok(levels)
    }

    fn needs_rebuild_for_packs(&self, env: &Env, wanted: &[PackRef]) -> Result<bool> {
        let file = modkit::game_file_hinted(env, self.adb)?;
        Ok(packs::needed(wanted).iter().any(|pack| !file.has_pack(&pack.sha256)))
    }

    fn sync_packs(&self, env: &Env, job: &mut Job) -> Result<Outcome> {
        packs::sync(env, self.adb, job)
    }

    fn packs(&self, env: &Env) -> Result<Vec<packs::Listed>> {
        packs::list(env, Some(self.adb))
    }

    fn remove_pack(&self, env: &Env, sha256: &str) -> Result<()> {
        packs::remove(env, Some(self.adb), sha256)
    }
}

pub struct Steam<'a> {
    pub system: &'a dyn steam::System,
    pub kit: &'a dyn steam::Kit,
}

impl Steam<'_> {
    fn present(&self) -> Result<Vec<String>> {
        Ok(steam::list_levels(self.system)?.iter().map(|level| packs::level_key(&level.name)).collect())
    }

    fn place(&self, env: &Env) -> Result<(packs::Headset, modkit::GameFile)> {
        let records = packs::reconcile_at(&env.data, steam::RECORD_KEY, &self.present()?)?;
        Ok((records, steam::status(env, self.system, self.kit)?.game_file()))
    }
}

impl Target for Steam<'_> {
    fn kind(&self) -> &'static str {
        "steam"
    }

    fn detect(&self, env: &Env) -> Result<bool> {
        Ok(steam::locate(env, self.system).ok().flatten().is_some())
    }

    fn eligibility(&self, env: &Env) -> Result<Eligibility> {
        let found = steam::locate(env, self.system);
        Ok(match found {
            Ok(Some(install)) => match steam::eligible(&install) {
                Ok(()) => Eligibility { ok: true, message: String::new(), hint: String::new() },
                Err(error) => Eligibility { ok: false, message: error.message, hint: error.hint },
            },
            Ok(None) => Eligibility { ok: false, message: "Pistol Whip was not found in your Steam libraries.".into(), hint: String::new() },
            Err(error) => Eligibility { ok: false, message: error.message, hint: error.hint },
        })
    }

    fn status(&self, env: &Env) -> Result<serde_json::Value> {
        Ok(serde_json::to_value(steam::status(env, self.system, self.kit)?).expect("serialise"))
    }

    fn setup(&self, env: &Env, job: &mut Job, without_missing_packs: bool) -> Result<Outcome> {
        steam::setup_keeping(env, self.system, self.kit, job, without_missing_packs)
    }

    fn restore(&self, env: &Env, job: &mut Job) -> Result<Outcome> {
        steam::restore(env, self.system, self.kit, job)
    }

    fn install_level(&self, env: &Env, request: &Request, job: &mut Job) -> Result<Installed> {
        install::install_to(env, install::Dest::Steam(self.system, self.kit), request, job)
    }

    fn remove_level(&self, env: &Env, name: &str, location: &str) -> Result<Vec<PackRef>> {
        steam::remove_level(self.system, name, location)?;
        Ok(packs::after_removal_at(env, steam::RECORD_KEY, name, &|| Ok(steam::status(env, self.system, self.kit)?.game_file())).unwrap_or_default())
    }

    fn list_installed(&self, env: &Env) -> Result<Vec<InstalledLevel>> {
        let mut levels = steam::list_levels(self.system)?;
        let file = steam::status(env, self.system, self.kit).ok().map(|status| status.game_file());
        packs::flag_installed_at(env, steam::RECORD_KEY, file.as_ref(), &mut levels);
        crate::versions::annotate(&env.data, steam::RECORD_KEY, &mut levels);
        Ok(levels)
    }

    fn needs_rebuild_for_packs(&self, env: &Env, wanted: &[PackRef]) -> Result<bool> {
        let file = steam::status(env, self.system, self.kit)?.game_file();
        Ok(packs::needed(wanted).iter().any(|pack| !file.has_pack(&pack.sha256)))
    }

    fn sync_packs(&self, env: &Env, job: &mut Job) -> Result<Outcome> {
        steam::sync_packs(env, self.system, self.kit, job)
    }

    fn packs(&self, env: &Env) -> Result<Vec<packs::Listed>> {
        packs::list_at(env, Some(self.place(env)?))
    }

    fn remove_pack(&self, env: &Env, sha256: &str) -> Result<()> {
        packs::remove_with(env, &|| self.packs(env), sha256)
    }
}

/// The steps a job shows on a target, before it starts.
pub fn steps(kind: &str, target: &str, request: &Request) -> Option<Vec<String>> {
    let owned = |labels: &[&str]| labels.iter().map(|label| label.to_string()).collect::<Vec<_>>();
    let steam = target == "steam";
    Some(match kind {
        "install" => owned(install::steps(request)),
        "patch" if steam => owned(&steam::SETUP_STEPS),
        "patch" => owned(&modkit::PATCH_STEPS),
        "restore" if steam => owned(&steam::RESTORE_STEPS),
        "restore" => owned(&modkit::RESTORE_STEPS),
        "packs_sync" if steam => owned(&steam::SYNC_STEPS),
        "packs_sync" => owned(&packs::SYNC_STEPS),
        _ => return None,
    })
}

/// A target named by the window: "steam", or a headset's serial.
pub fn refuse_steam_here() -> crate::error::AppError {
    err("steam_unsupported", "Steam is supported in the Windows app.", "On this computer Gunkata works with a Quest headset over USB.")
}
