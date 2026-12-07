-- AgriSetu AI - PostgreSQL schema (generated from backend/app/models.py; do not edit by hand)
-- Regenerate: cd backend && python scripts/export_schema.py

CREATE TABLE users (
	id SERIAL NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(200) NOT NULL, 
	phone VARCHAR(20), 
	password_hash VARCHAR(200) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	language VARCHAR(10) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_role ON users (role);

CREATE TABLE weather_records (
	id SERIAL NOT NULL, 
	lat_round FLOAT NOT NULL, 
	lng_round FLOAT NOT NULL, 
	fetched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	payload JSON NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_weather_loc ON weather_records (lat_round, lng_round);

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	action VARCHAR(60) NOT NULL, 
	entity VARCHAR(40), 
	entity_id INTEGER, 
	detail JSON NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE TABLE complaints (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	subject VARCHAR(200) NOT NULL, 
	body TEXT NOT NULL, 
	entity VARCHAR(40), 
	entity_id INTEGER, 
	status VARCHAR(10) NOT NULL, 
	resolution TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_complaints_status ON complaints (status);
CREATE INDEX ix_complaints_user_id ON complaints (user_id);

CREATE TABLE farmer_profiles (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	experience_years INTEGER NOT NULL, 
	preferred_crops JSON NOT NULL, 
	soil_preference JSON NOT NULL, 
	desired_area_min FLOAT, 
	desired_area_max FLOAT, 
	preferred_state VARCHAR(80), 
	preferred_district VARCHAR(80), 
	lat FLOAT, 
	lng FLOAT, 
	max_distance_km FLOAT, 
	irrigation_required BOOLEAN NOT NULL, 
	budget_max_rent_per_acre FLOAT, 
	investment_capacity_rs FLOAT, 
	preferred_farmer_share INTEGER, 
	bio TEXT, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE landowner_profiles (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	address TEXT, 
	city VARCHAR(80), 
	bio TEXT, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE lands (
	id SERIAL NOT NULL, 
	owner_id INTEGER NOT NULL, 
	title VARCHAR(160) NOT NULL, 
	description TEXT, 
	state VARCHAR(80) NOT NULL, 
	district VARCHAR(80), 
	village VARCHAR(120), 
	lat FLOAT, 
	lng FLOAT, 
	area_acres FLOAT NOT NULL, 
	soil_type VARCHAR(20) NOT NULL, 
	irrigation VARCHAR(20) NOT NULL, 
	water_notes TEXT, 
	expected_rent_per_acre_year FLOAT, 
	preferred_farmer_share INTEGER, 
	lease_type VARCHAR(10) NOT NULL, 
	available_from DATE, 
	min_lease_months INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_lands_district ON lands (district);
CREATE INDEX ix_lands_irrigation ON lands (irrigation);
CREATE INDEX ix_lands_lat_lng ON lands (lat, lng);
CREATE INDEX ix_lands_owner_id ON lands (owner_id);
CREATE INDEX ix_lands_soil_type ON lands (soil_type);
CREATE INDEX ix_lands_state ON lands (state);
CREATE INDEX ix_lands_status ON lands (status);

CREATE TABLE notifications (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	body TEXT NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	link VARCHAR(200), 
	read BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE farm_plans (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	land_id INTEGER, 
	season VARCHAR(10) NOT NULL, 
	inputs JSON NOT NULL, 
	result JSON NOT NULL, 
	recommended_crop VARCHAR(30) NOT NULL, 
	expected_profit_rs FLOAT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
	FOREIGN KEY(land_id) REFERENCES lands (id) ON DELETE CASCADE
);
CREATE INDEX ix_farm_plans_land_id ON farm_plans (land_id);
CREATE INDEX ix_farm_plans_recommended_crop ON farm_plans (recommended_crop);
CREATE INDEX ix_farm_plans_user_id ON farm_plans (user_id);

CREATE TABLE land_images (
	id SERIAL NOT NULL, 
	land_id INTEGER NOT NULL, 
	path VARCHAR(300) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(land_id) REFERENCES lands (id) ON DELETE CASCADE
);
CREATE INDEX ix_land_images_land_id ON land_images (land_id);

CREATE TABLE soil_profiles (
	id SERIAL NOT NULL, 
	land_id INTEGER NOT NULL, 
	ph FLOAT, 
	nitrogen FLOAT, 
	phosphorus FLOAT, 
	potassium FLOAT, 
	organic_carbon FLOAT, 
	tested_on DATE, 
	source VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (land_id), 
	FOREIGN KEY(land_id) REFERENCES lands (id) ON DELETE CASCADE
);

CREATE TABLE lease_requests (
	id SERIAL NOT NULL, 
	land_id INTEGER NOT NULL, 
	farmer_id INTEGER NOT NULL, 
	season VARCHAR(10) NOT NULL, 
	proposed_crop VARCHAR(30), 
	proposed_farmer_share INTEGER NOT NULL, 
	settlement_mode VARCHAR(20) NOT NULL, 
	message TEXT, 
	farm_plan_id INTEGER, 
	status VARCHAR(15) NOT NULL, 
	response_note TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	responded_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(land_id) REFERENCES lands (id) ON DELETE CASCADE, 
	FOREIGN KEY(farmer_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(farm_plan_id) REFERENCES farm_plans (id) ON DELETE SET NULL
);
CREATE INDEX ix_lease_requests_farmer_id ON lease_requests (farmer_id);
CREATE INDEX ix_lease_requests_land_id ON lease_requests (land_id);
CREATE INDEX ix_lease_requests_status ON lease_requests (status);

CREATE TABLE lease_agreements (
	id SERIAL NOT NULL, 
	request_id INTEGER, 
	land_id INTEGER NOT NULL, 
	farmer_id INTEGER NOT NULL, 
	owner_id INTEGER NOT NULL, 
	crop VARCHAR(30) NOT NULL, 
	season VARCHAR(10) NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	farmer_share_pct INTEGER NOT NULL, 
	settlement_mode VARCHAR(20) NOT NULL, 
	owner_pays JSON NOT NULL, 
	terms JSON NOT NULL, 
	plan_snapshot JSON NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	owner_accepted_at TIMESTAMP WITH TIME ZONE, 
	farmer_accepted_at TIMESTAMP WITH TIME ZONE, 
	harvest_quantity_q FLOAT, 
	sale_price_per_q FLOAT, 
	settlement JSON, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (request_id), 
	FOREIGN KEY(request_id) REFERENCES lease_requests (id) ON DELETE SET NULL, 
	FOREIGN KEY(land_id) REFERENCES lands (id) ON DELETE CASCADE, 
	FOREIGN KEY(farmer_id) REFERENCES users (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE INDEX ix_lease_agreements_farmer_id ON lease_agreements (farmer_id);
CREATE INDEX ix_lease_agreements_land_id ON lease_agreements (land_id);
CREATE INDEX ix_lease_agreements_owner_id ON lease_agreements (owner_id);
CREATE INDEX ix_lease_agreements_status ON lease_agreements (status);

CREATE TABLE expenses (
	id SERIAL NOT NULL, 
	agreement_id INTEGER NOT NULL, 
	head VARCHAR(20) NOT NULL, 
	amount_rs FLOAT NOT NULL, 
	paid_by VARCHAR(10) NOT NULL, 
	spent_on DATE NOT NULL, 
	note TEXT, 
	created_by INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(agreement_id) REFERENCES lease_agreements (id) ON DELETE CASCADE, 
	FOREIGN KEY(created_by) REFERENCES users (id)
);
CREATE INDEX ix_expenses_agreement_id ON expenses (agreement_id);
