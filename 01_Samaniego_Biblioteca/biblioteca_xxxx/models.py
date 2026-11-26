from django.conf import settings
from django.db import models
class Autor(models.Model):
 nombre=models.CharField(max_length=140); nacionalidad=models.CharField(max_length=80); biografia=models.TextField(blank=True)
 def __str__(self): return self.nombre
class Libro(models.Model):
 isbn=models.CharField(max_length=20,unique=True); titulo=models.CharField(max_length=220); autor=models.ForeignKey(Autor,on_delete=models.PROTECT,related_name='libros'); editorial=models.CharField(max_length=120); anio=models.PositiveSmallIntegerField(); categoria=models.CharField(max_length=80); stock=models.PositiveIntegerField(default=0); estante=models.CharField(max_length=30); piso=models.PositiveSmallIntegerField(default=1)
 def __str__(self): return self.titulo
class Usuario(models.Model):
 user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='perfil_biblioteca'); tipo=models.CharField(max_length=20,choices=[('estudiante','Estudiante'),('docente','Docente')]); carrera=models.CharField(max_length=100); telefono=models.CharField(max_length=30,blank=True)
 def __str__(self): return self.user.get_full_name() or self.user.username
class Prestamo(models.Model):
 ESTADOS=[('activo','Activo'),('devuelto','Devuelto'),('vencido','Vencido')]
 usuario=models.ForeignKey(Usuario,on_delete=models.CASCADE,related_name='prestamos'); libro=models.ForeignKey(Libro,on_delete=models.PROTECT,related_name='prestamos'); fecha_prestamo=models.DateField(auto_now_add=True); fecha_devolucion=models.DateField(); estado=models.CharField(max_length=12,choices=ESTADOS,default='activo')
 def __str__(self): return f'{self.libro} → {self.usuario}'
