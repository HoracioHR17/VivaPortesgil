from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class Rol(models.TextChoices):
    ADMINISTRADOR = "administrador", "Administrador"
    INQUILINO = "inquilino", "Inquilino"


class UsuarioManager(BaseUserManager):
    def get_by_natural_key(self, correo):
        return self.get(correo__iexact=correo)

    def create_user(self, correo, password=None, rol=Rol.INQUILINO, **extra):
        usuario = self.model(correo=correo.strip().lower(), rol=rol, **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, correo, password=None, **extra):
        return self.create_user(correo, password, rol=Rol.ADMINISTRADOR, **extra)


class Usuario(AbstractBaseUser):
    password = models.CharField("contraseña", max_length=128, db_column="password_hash")
    correo = models.EmailField("correo", unique=True)
    rol = models.CharField(max_length=20, choices=Rol.choices)
    activo = models.BooleanField(default=True)
    debe_cambiar_password = models.BooleanField(default=False)
    intentos_fallidos = models.PositiveSmallIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "correo"
    EMAIL_FIELD = "correo"
    objects = UsuarioManager()

    class Meta:
        db_table = "usuario"
        constraints = [
            models.CheckConstraint(condition=models.Q(rol__in=Rol.values), name="usuario_rol_valido"),
            models.UniqueConstraint(Lower("correo"), name="usuario_correo_unico_sin_mayusculas"),
        ]

    def __str__(self):
        return self.correo

    @property
    def is_active(self):
        return self.activo

    @property
    def es_admin(self):
        return self.rol == Rol.ADMINISTRADOR
