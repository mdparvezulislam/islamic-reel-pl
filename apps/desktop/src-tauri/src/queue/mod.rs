use std::sync::Arc;
use tokio::sync::{Mutex, OwnedMutexGuard};

/// Global Single Heavy-Job Mutex protecting Mac Mini M1 (8 GB Unified RAM).
/// Guarantees Ollama (qwen3:4b), Playwright/Three.js rendering, mlx-whisper,
/// and Blender NEVER execute concurrently.
#[derive(Clone, Default)]
pub struct HeavyJobScheduler {
    lock: Arc<Mutex<Option<String>>>,
}

impl HeavyJobScheduler {
    pub fn new() -> Self {
        Self {
            lock: Arc::new(Mutex::new(None)),
        }
    }

    pub async fn acquire(&self, job_label: impl Into<String>) -> OwnedMutexGuard<Option<String>> {
        let mut guard = self.lock.clone().lock_owned().await;
        *guard = Some(job_label.into());
        guard
    }

    pub fn active_job(&self) -> Option<String> {
        self.lock.try_lock().ok().and_then(|g| g.clone())
    }
}
