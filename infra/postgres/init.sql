-- Exécuté une seule fois, à la création du volume.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE DATABASE aquapulse_test OWNER aquapulse;
\connect aquapulse_test
CREATE EXTENSION IF NOT EXISTS postgis;
