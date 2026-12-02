from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):
    model_config = {"populate_by_name": True}

    correo: str = Field(alias="usuario", min_length=3, max_length=150)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("correo")
    @classmethod
    def normalizar_usuario(cls, value: str) -> str:
        return value.strip().lower()
