-- 2. user_profiles  (1:1 with users, shared primary key)    [Irmak Lorin Şahin]
-- Optional personal details; created in the same transaction as the account.
CREATE TABLE user_profiles (
    user_id          INT          NOT NULL,
    bio              VARCHAR(500),
    preferred_style  VARCHAR(20),
    top_size         VARCHAR(4),
    shoe_size        DECIMAL(3,1),
    theme            VARCHAR(10)  NOT NULL DEFAULT 'green',   -- colour scheme of the site for this user
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT pk_user_profiles PRIMARY KEY (user_id),
    CONSTRAINT fk_profiles_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT chk_profiles_style CHECK (preferred_style IN
        ('Casual','Classic','Sporty','Minimal','Streetwear','Bohemian','Formal')),
    CONSTRAINT chk_profiles_top_size CHECK (top_size IN
        ('XXS','XS','S','M','L','XL','XXL','3XL')),
    CONSTRAINT chk_profiles_shoe_size CHECK (shoe_size BETWEEN 30 AND 50),
    CONSTRAINT chk_profiles_theme CHECK (theme IN ('green', 'pink', 'dark'))
);
