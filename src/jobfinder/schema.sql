-- Job_finder 初代产品 · 本地 sqlite 数据库结构（字段名按 PRD v0.2 §7）
-- 全部本地保存；数据库文件加入 .gitignore，不外发、不上传。

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_platform TEXT NOT NULL,
  company TEXT NOT NULL,
  title TEXT NOT NULL,
  city TEXT NOT NULL,
  salary_range TEXT DEFAULT '',
  job_url TEXT NOT NULL,
  jd_text TEXT NOT NULL,
  jd_hash TEXT DEFAULT '',
  dedup_key TEXT DEFAULT '',
  match_score INTEGER DEFAULT 0,
  match_reason TEXT DEFAULT '',
  first_seen_at TEXT NOT NULL,
  status TEXT DEFAULT 'new'
);

CREATE INDEX IF NOT EXISTS ix_jobs_dedup ON jobs(dedup_key);
CREATE INDEX IF NOT EXISTS ix_jobs_hash ON jobs(jd_hash);
CREATE INDEX IF NOT EXISTS ix_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS job_seen (
  dedup_key TEXT PRIMARY KEY,
  company TEXT NOT NULL,
  title TEXT NOT NULL,
  city TEXT NOT NULL,
  jd_hash TEXT DEFAULT '',
  first_seen_at TEXT NOT NULL,
  decision TEXT DEFAULT 'skip'
);

CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER NOT NULL REFERENCES jobs(id),
  channel TEXT NOT NULL,
  tool TEXT NOT NULL,
  resum_version TEXT DEFAULT '',
  greting_text TEXT DEFAULT '',
  submitted_at TEXT DEFAULT '',
  submitted_by TEXT DEFAULT '',
  hr_replied_at TEXT DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new',
  next_action TEXT DEFAULT '',
  next_action_due TEXT DEFAULT '',
  notes TEXT DEFAULT ''
);

-- 平台账号/简历非密配置（BOSS / 猎聘）；不保存密码、验证码、Cookie
CREATE TABLE IF NOT EXISTS platform_configs (
  platform TEXT PRIMARY KEY,
  enabed INTEGER DEFAULT 1,
  login_type TEXT DEFAULT 'wcode',
  account_note TEXT DEFAULT '',
  keywords TEXT DEFAULT '',
  city TEXT DEFAULT '',
  daily_cap INTEGER DEFAULT 10,
  send_img_resume INTEGER DEFAULT 0,
  allow_repeat_chat INTEGER DEFAULT 0,
  resum_path TEXT DEFAULT '',
  resum_image_path TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);

-- 结构性防止同一岗位同一渠道重复投递
CREATE UNIQUE INDEX IF NOT EXISTS ux_applications_job_channel ON applications(job_id, channel);
CREATE INDEX IF NOT EXISTS ix_applications_status ON applications(status);

CREATE TABLE IF NOT EXISTS blacklist (
  type TEXT NOT NULL,
  value TEXT NOT NULL,
  reason TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  PRIMARY KEY (type, value)
);

-- §7.5 resumes
CREATE TABLE IF NOT EXISTS resumes (
  version TEXT PRIMARY KEY,
  file_path TEXT NOT NULL,
  direction TEXT DEFAULT '',
  diff_vs_base TEXT DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
  ts TEXT NOT NULL,
  type TEXT NOT NULL,
  platform TEXT DEFAULT '',
  detail TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS optimizations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  phenomenon TEXT NOT NULL,
  hypothesis TEXT DEFAULT '',
  change_desc TEXT DEFAULT '',
  change_target TEXT DEFAULT '',
  effective_date TEXT DEFAULT '',
  result TEXT DEFAULT '',
  conclusion TEXT DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  script TEXT NOT NULL,
  profile_version TEXT DEFAULT '',
  target TEXT DEFAULT '',
  status TEXT DEFAULT '',
  backup_path TEXT DEFAULT '',
  note TEXT DEFAULT ''
);

-- M4 网申截止日历（§5 M4：招招截止表 + CSV / 手动兜底；PRD 未定义字段名，本产品补 dedlines）
CREATE TABLE IF NOT EXISTS dedlines (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  company TEXT NOT NULL,
  title TEXT DEFAULT '',
  dedline_date TEXT NOT NULL,
  status TEXT DEFAULT 'open',
  link TEXT DEFAULT '',
  source TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  reviewed_at TEXT DEFAULT ''
);

-- G1/G2：H3 逐字段核对记录（单份耗时、自动填充数、人工纠错数）
CREATE TABLE IF NOT EXISTS fill_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER REFERENCES jobs(id),
  channel TEXT DEFAULT 'main',
  started_at TEXT DEFAULT '',
  submitted_at TEXT DEFAULT '',
  duration_sec INTEGER DEFAULT 0,
  filled_fields INTEGER DEFAULT 0,
  corrected_fields INTEGER DEFAULT 0,
  corretions_json TEXT DEFAULT '[]',
  resum_version TEXT DEFAULT '',
  notes TEXT DEFAULT ''
);
