-- EA Sports FC 26 Player Database Schema

-- Main players table with basic information
CREATE TABLE players (
    player_id INT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    overall_rating INT NOT NULL,
    position VARCHAR(10) NOT NULL,
    age INT,
    nationality VARCHAR(100),
    league VARCHAR(100),
    club VARCHAR(100),

    -- Physical attributes
    height_cm INT,
    height_display VARCHAR(20),
    weight_kg INT,
    weight_display VARCHAR(20),
    preferred_foot VARCHAR(10),
    weak_foot INT,
    skill_moves INT,
    card_image_path VARCHAR(255),

    -- Timestamps
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_overall_rating (overall_rating),
    INDEX idx_position (position),
    INDEX idx_club (club),
    INDEX idx_nationality (nationality)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Alternative positions for players
CREATE TABLE player_alt_positions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT NOT NULL,
    position VARCHAR(10) NOT NULL,

    FOREIGN KEY (player_id) REFERENCES players(player_id) ON DELETE CASCADE,
    UNIQUE KEY unique_player_position (player_id, position)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Player attributes (all numeric stats)
CREATE TABLE player_attributes (
    player_id INT PRIMARY KEY,

    -- Pace attributes
    pace INT,
    acceleration INT,
    sprint_speed INT,

    -- Shooting attributes
    shooting INT,
    positioning INT,
    finishing INT,
    shot_power INT,
    long_shots INT,
    volleys INT,
    penalties INT,

    -- Passing attributes
    passing INT,
    vision INT,
    crossing INT,
    free_kick_accuracy INT,
    short_passing INT,
    long_passing INT,
    curve INT,

    -- Dribbling attributes
    dribbling INT,
    agility INT,
    balance INT,
    reactions INT,
    ball_control INT,
    dribbling_skill INT,  -- Named differently to avoid conflict with main dribbling
    composure INT,

    -- Defending attributes
    defending INT,
    interceptions INT,
    heading_accuracy INT,
    def_awareness INT,
    standing_tackle INT,
    sliding_tackle INT,

    -- Physicality attributes
    physicality INT,
    jumping INT,
    stamina INT,
    strength INT,
    aggression INT,

    FOREIGN KEY (player_id) REFERENCES players(player_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- PlayStyles master table
CREATE TABLE playstyles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    is_plus BOOLEAN DEFAULT FALSE,
    category VARCHAR(50),

    INDEX idx_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Junction table for player PlayStyles
CREATE TABLE player_playstyles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT NOT NULL,
    playstyle_id INT NOT NULL,

    FOREIGN KEY (player_id) REFERENCES players(player_id) ON DELETE CASCADE,
    FOREIGN KEY (playstyle_id) REFERENCES playstyles(id) ON DELETE CASCADE,
    UNIQUE KEY unique_player_playstyle (player_id, playstyle_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Player URLs discovered from pagination
CREATE TABLE player_urls (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT,
    player_url VARCHAR(500) UNIQUE NOT NULL,
    discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_scraped_at TIMESTAMP NULL,
    scrape_count INT DEFAULT 0,

    FOREIGN KEY (player_id) REFERENCES players(player_id) ON DELETE CASCADE,
    INDEX idx_player_id (player_id),
    INDEX idx_last_scraped (last_scraped_at),
    INDEX idx_discovered (discovered_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Scraping log to track progress
CREATE TABLE scraping_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    player_id INT,
    player_url VARCHAR(500),
    status ENUM('pending', 'success', 'error') DEFAULT 'pending',
    error_message TEXT,
    attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_status (status),
    INDEX idx_player_id (player_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
