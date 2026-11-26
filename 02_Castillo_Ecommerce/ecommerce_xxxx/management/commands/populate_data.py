from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.contrib.auth.models import Group
from ecommerce_xxxx.models import Categoria,Producto,Carrito,Orden,ItemOrden,Resena
from decimal import Decimal
class Command(BaseCommand):
 help='Genera 100 productos, 20 usuarios, 50 órdenes y reseñas demo.'
 def handle(self,*args,**kwargs):
  admin,_=User.objects.get_or_create(username='admin',defaults={'email':'admin@tecnomarket.demo','is_staff':True,'is_superuser':True});admin.is_staff=True;admin.is_superuser=True;admin.set_password('admin12345');admin.save()
  seller_group,_=Group.objects.get_or_create(name='Vendedor')
  seller,_=User.objects.get_or_create(username='vendedor_demo',defaults={'email':'vendedor@tecnomarket.demo','first_name':'Vendedor Demo'})
  seller.set_password('demo12345');seller.save();seller.groups.add(seller_group)
  cats=[]
  for name in ['Laptops','Smartphones','Componentes','Accesorios']: cats.append(Categoria.objects.get_or_create(nombre=name,defaults={'descripcion':f'Catálogo de {name.lower()}','imagen':f'https://example.com/{name.lower()}.jpg'})[0])
  products=[]
  for i in range(100):
   p,_=Producto.objects.get_or_create(sku=f'TM-{i+1:05d}',defaults={'nombre':f'{["Laptop","Smartphone","SSD","Teclado"][i%4]} Pro {i+1}','descripcion':'Producto demo con garantía y envío nacional.','marca':['Dell','Lenovo','Samsung','Logitech'][i%4],'categoria':cats[i%4],'vendedor':seller,'precio':Decimal(250+i*13%4500),'descuento':[0,5,10,15][i%4],'stock':12,'imagenes':[f'https://example.com/producto-{i+1}.jpg'],'especificaciones':{'garantia':'12 meses','color':['negro','plata','azul'][i%3]}})
   if p.vendedor_id is None:
    p.vendedor=seller;p.save(update_fields=['vendedor'])
   products.append(p)
  users=[]
  for i in range(20):
   u,_=User.objects.get_or_create(username=f'cliente{i+1}',defaults={'first_name':f'Cliente {i+1}','last_name':'Demo','email':f'cliente{i+1}@demo.pe'});u.set_password('demo12345');u.save();Carrito.objects.get_or_create(usuario=u);users.append(u)
  for i in range(50):
   u=users[i%20]; p=products[i]; o,_=Orden.objects.get_or_create(usuario=u,direccion_envio=f'Av. Demo {i+10}, Lima',metodo_pago='tarjeta',defaults={'estado':'entregada','total':(p.precio+products[i+50].precio)*Decimal('1.18')})
   for product in (p,products[i+50]):
    ItemOrden.objects.get_or_create(orden=o,producto=product,defaults={'nombre_snapshot':product.nombre,'precio_unitario':product.precio,'cantidad':1})
  ratings=[5,4,4,3,5]
  for i in range(100):
   order_index=i%50;u=users[order_index%20];p=products[i]; Resena.objects.get_or_create(usuario=u,producto=p,defaults={'calificacion':ratings[i%5],'titulo':'Buena compra','comentario':'Producto conforme a la descripción y entrega satisfactoria.'})
  self.stdout.write(self.style.SUCCESS('Datos listos: 100 productos, 20 clientes, 1 vendedor, 50 órdenes, 100 reseñas. admin/admin12345; vendedor_demo y cliente1..20/demo12345'))
