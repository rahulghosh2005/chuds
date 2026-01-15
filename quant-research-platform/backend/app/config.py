from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator, HttpUrl
from typing import Literal
import re


class Settings(BaseSettings):
    """Application settings loaded from environment variables with validation."""
    
    # Database Configuration
    database_url: str = Field(..., description="PostgreSQL database connection URL")
    
    # Redis Configuration
    redis_url: str = Field(..., description="Redis connection URL")
    
    # Security Configuration
    secret_key: str = Field(..., description="Secret key for JWT token signing")
    algorithm: str = Field(default="HS256", description="Algorithm for JWT token encoding")
    access_token_expire_minutes: int = Field(default=30, description="Access token expiration time in minutes")
    
    # S3 Configuration
    s3_endpoint_url: str = Field(..., description="S3 endpoint URL")
    s3_access_key_id: str = Field(..., description="S3 access key")
    s3_secret_access_key: str = Field(..., description="S3 secret key")
    s3_bucket_name: str = Field(..., description="S3 bucket name")
    
    # Celery Configuration
    celery_broker_url: str = Field(..., description="Celery broker URL (Redis)")
    celery_result_backend: str = Field(..., description="Celery result backend URL (Redis)")
    
    # Environment Configuration
    environment: Literal["development", "production", "staging", "test"] = Field(
        default="development", 
        description="Application environment"
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", 
        description="Logging level"
    )
    
    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Validate database URL format."""
        if not v.startswith(("postgresql://", "postgresql+psycopg2://")):
            raise ValueError("database_url must start with postgresql:// or postgresql+psycopg2://")
        return v
    
    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, v: str) -> str:
        """Validate Redis URL format."""
        if not v.startswith(("redis://", "rediss://")):
            raise ValueError("redis_url must start with redis:// or rediss://")
        return v
    
    @field_validator("secret_key")
    @classmethod
    def validate_secret_key(cls, v: str, info) -> str:
        """Validate secret key strength."""
        environment = info.data.get("environment", "development")
        if environment == "production":
            if len(v) < 32:
                raise ValueError("secret_key must be at least 32 characters in production")
            if not re.search(r'[A-Z]', v) or not re.search(r'[a-z]', v) or not re.search(r'[0-9]', v):
                raise ValueError("secret_key must contain uppercase, lowercase, and numbers in production")
        return v
    
    @field_validator("algorithm")
    @classmethod
    def validate_algorithm(cls, v: str) -> str:
        """Validate JWT algorithm."""
        allowed_algorithms = ["HS256", "HS384", "HS512", "RS256", "RS384", "RS512"]
        if v not in allowed_algorithms:
            raise ValueError(f"algorithm must be one of {allowed_algorithms}")
        return v
    
    @field_validator("access_token_expire_minutes")
    @classmethod
    def validate_token_expire(cls, v: int) -> int:
        """Validate token expiration time."""
        if v < 1 or v > 1440:  # Between 1 minute and 24 hours
            raise ValueError("access_token_expire_minutes must be between 1 and 1440")
        return v
    
    @field_validator("s3_endpoint_url")
    @classmethod
    def validate_s3_endpoint(cls, v: str) -> str:
        """Validate S3 endpoint URL."""
        if not v.startswith(("http://", "https://")):
            raise ValueError("s3_endpoint_url must start with http:// or https://")
        return v
    
    @field_validator("s3_bucket_name")
    @classmethod
    def validate_bucket_name(cls, v: str) -> str:
        """Validate S3 bucket name."""
        if not re.match(r'^[a-z0-9][a-z0-9-]*[a-z0-9]$', v):
            raise ValueError("s3_bucket_name must contain only lowercase letters, numbers, and hyphens")
        if len(v) < 3 or len(v) > 63:
            raise ValueError("s3_bucket_name must be between 3 and 63 characters")
        return v
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        allowed_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in allowed_levels:
            raise ValueError(f"log_level must be one of {allowed_levels}")
        return v.upper()
    
    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "development"
    
    @property
    def is_test(self) -> bool:
        """Check if running in test environment."""
        return self.environment == "test"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        validate_assignment=True
    )


# Global settings instance
settings = Settings()
