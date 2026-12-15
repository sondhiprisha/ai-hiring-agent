-- AI Hiring Agent - MySQL schema
-- Run once:  mysql -u root -p < database/schema.sql
-- (or: python scripts/init_db.py)

CREATE DATABASE IF NOT EXISTS ai_hiring
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ai_hiring;

-- One row per job opening (the JD HR uploads)
CREATE TABLE IF NOT EXISTS jobs (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    title         VARCHAR(200) NOT NULL,
    description   MEDIUMTEXT   NOT NULL,
    top_n         INT          NOT NULL DEFAULT 3,
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
);

-- One row per uploaded resume.
-- status walks this path:
--   scored -> shortlisted -> approved -> interview_scheduled -> selected -> offered
--   (rejected / not_selected / extraction_failed are dead ends, score_failed can be retried)
CREATE TABLE IF NOT EXISTS candidates (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    job_id          INT          NOT NULL,
    name            VARCHAR(200),
    email           VARCHAR(200),
    phone           VARCHAR(50),
    file_name       VARCHAR(255) NOT NULL,
    resume_text     MEDIUMTEXT,
    score           DECIMAL(5,2),
    matched_skills  JSON,
    missing_skills  JSON,
    experience_years DECIMAL(4,1),
    summary         TEXT,
    rank_position   INT,
    status          ENUM('extraction_failed','score_failed','scored','shortlisted','approved','rejected',
                         'interview_scheduled','selected','not_selected','offered')
                    NOT NULL DEFAULT 'scored',
    hr_note         TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_cand_job FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    INDEX idx_job_status (job_id, status)
);

CREATE TABLE IF NOT EXISTS interviews (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    candidate_id    INT          NOT NULL,
    scheduled_at    DATETIME     NOT NULL,      -- stored in local TIMEZONE from .env
    duration_min    INT          NOT NULL DEFAULT 45,
    mode            VARCHAR(30)  NOT NULL DEFAULT 'Online',
    location        VARCHAR(500),               -- meeting link or office address
    interviewer     VARCHAR(200),
    questions       JSON,
    invite_sent     BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_int_cand FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS offers (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    candidate_id    INT          NOT NULL,
    position        VARCHAR(200) NOT NULL,
    annual_ctc      VARCHAR(100) NOT NULL,
    joining_date    DATE         NOT NULL,
    pdf_path        VARCHAR(500),
    sent_at         TIMESTAMP    NULL,
    created_at      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_off_cand FOREIGN KEY (candidate_id) REFERENCES candidates(id) ON DELETE CASCADE
);
