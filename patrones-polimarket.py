from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from threading import Lock

# ============================================================
# CLASES DE DOMINIO
# ============================================================

@dataclass
class Cliente:
    id: str
    nombre: str
    compras_historicas: int = 0

@dataclass
class Producto:
    id: str
    nombre: str
    precio: float
    stock: int = 0

@dataclass
class ProductoVenta:
    producto_id: str
    cantidad: int
    precio_unitario: float

@dataclass
class Vendedor:
    id: str
    nombre: str
    documento: str
    activo: bool = True

@dataclass
class Venta:
    pedido_id: str
    cliente: Cliente
    fecha: datetime
    total: float = 0.0

# ============================================================
# PATRÓN 1: SINGLETON - Autorización centralizada
# ============================================================

class AutorizacionManager:
    _instancia: Optional[AutorizacionManager] = None
    _lock: Lock = Lock()

    def __new__(cls) -> AutorizacionManager:
        if cls._instancia is None:
            with cls._lock:
                if cls._instancia is None:
                    cls._instancia = super().__new__(cls)
                    cls._instancia._vendedores: Dict[str, Vendedor] = {}
        return cls._instancia

    @classmethod
    def get_instancia(cls) -> AutorizacionManager:
        return cls()

    def autorizar_vendedor(self, vendedor: Vendedor) -> bool:
        if vendedor.id not in self._vendedores:
            self._vendedores[vendedor.id] = vendedor
            print(f"[RRHH] Vendedor {vendedor.nombre} autorizado")
            return True
        return False

    def revocar_autorizacion(self, vendedor_id: str) -> None:
        if vendedor_id in self._vendedores:
            del self._vendedores[vendedor_id]
            print(f"[RRHH] Autorización revocada: {vendedor_id}")

    def esta_autorizado(self, vendedor_id: str) -> bool:
        return vendedor_id in self._vendedores

    def obtener_vendedor(self, vendedor_id: str) -> Optional[Vendedor]:
        return self._vendedores.get(vendedor_id)


# ============================================================
# PATRÓN 2: OBSERVER - Notificación entre sistemas
# ============================================================

class TipoEvento(Enum):
    VENTA_REALIZADA = "venta_realizada"
    STOCK_BAJO = "stock_bajo"
    PEDIDO_ENVIADO = "pedido_enviado"

@dataclass
class EventoVenta:
    tipo: TipoEvento
    pedido_id: str
    productos: List[ProductoVenta]
    fecha: datetime = field(default_factory=datetime.now)


class IObservador(ABC):
    @abstractmethod
    def actualizar(self, evento: EventoVenta) -> None:
        pass


class EventManager:
    def __init__(self) -> None:
        self._observadores: List[IObservador] = []

    def suscribir(self, observador: IObservador) -> None:
        self._observadores.append(observador)

    def desuscribir(self, observador: IObservador) -> None:
        self._observadores.remove(observador)

    def notificar(self, evento: EventoVenta) -> None:
        for obs in self._observadores:
            obs.actualizar(evento)


class BodegaObserver(IObservador):
    def __init__(self, bodega_service: BodegaService) -> None:
        self._bodega = bodega_service

    def actualizar(self, evento: EventoVenta) -> None:
        if evento.tipo == TipoEvento.VENTA_REALIZADA:
            for prod in evento.productos:
                print(f"[Bodega] Reduciendo stock: {prod.producto_id} (-{prod.cantidad})")
                self._bodega.reducir_stock(prod.producto_id, prod.cantidad)


class EntregasObserver(IObservador):
    def actualizar(self, evento: EventoVenta) -> None:
        if evento.tipo == TipoEvento.VENTA_REALIZADA:
            print(f"[Entregas] Programando envío para pedido: {evento.pedido_id}")


class ProveedoresObserver(IObservador):
    STOCK_MINIMO: int = 10

    def __init__(self, proveedor_service: ProveedorService) -> None:
        self._proveedores = proveedor_service

    def actualizar(self, evento: EventoVenta) -> None:
        if evento.tipo == TipoEvento.STOCK_BAJO:
            print(f"[Proveedores] Generando orden de compra automática")
            self._proveedores.solicitar_reabastecimiento(evento.productos)


# ============================================================
# PATRÓN 3: STATE - Estados del pedido
# ============================================================

class IEstadoPedido(ABC):
    @property
    @abstractmethod
    def nombre(self) -> str:
        pass

    @abstractmethod
    def procesar(self, pedido: Pedido) -> None:
        pass

    @abstractmethod
    def enviar(self, pedido: Pedido) -> None:
        pass

    @abstractmethod
    def entregar(self, pedido: Pedido) -> None:
        pass

    @abstractmethod
    def cancelar(self, pedido: Pedido) -> None:
        pass


class EstadoCreado(IEstadoPedido):
    @property
    def nombre(self) -> str:
        return "Creado"

    def procesar(self, pedido: Pedido) -> None:
        print(f"[Pedido {pedido.id}] Procesando...")
        pedido.set_estado(EstadoProcesado())

    def enviar(self, pedido: Pedido) -> None:
        print("Error: No se puede enviar sin procesar")

    def entregar(self, pedido: Pedido) -> None:
        print("Error: No se puede entregar sin enviar")

    def cancelar(self, pedido: Pedido) -> None:
        print(f"[Pedido {pedido.id}] Cancelado")
        pedido.set_estado(EstadoCancelado())


class EstadoProcesado(IEstadoPedido):
    @property
    def nombre(self) -> str:
        return "Procesado"

    def procesar(self, pedido: Pedido) -> None:
        print("El pedido ya está procesado")

    def enviar(self, pedido: Pedido) -> None:
        print(f"[Pedido {pedido.id}] Enviando...")
        pedido.set_estado(EstadoEnEntrega())

    def entregar(self, pedido: Pedido) -> None:
        print("Error: Pedido aún no enviado")

    def cancelar(self, pedido: Pedido) -> None:
        print(f"[Pedido {pedido.id}] Cancelado, liberando stock...")
        pedido.set_estado(EstadoCancelado())


class EstadoEnEntrega(IEstadoPedido):
    @property
    def nombre(self) -> str:
        return "En Entrega"

    def procesar(self, pedido: Pedido) -> None:
        print("Pedido ya procesado")

    def enviar(self, pedido: Pedido) -> None:
        print("Pedido ya en camino")

    def entregar(self, pedido: Pedido) -> None:
        print(f"[Pedido {pedido.id}] Entregado exitosamente")
        pedido.set_estado(EstadoEntregado())

    def cancelar(self, pedido: Pedido) -> None:
        print("Error: No se puede cancelar en tránsito")


class EstadoEntregado(IEstadoPedido):
    @property
    def nombre(self) -> str:
        return "Entregado"

    def procesar(self, pedido: Pedido) -> None:
        print("Pedido finalizado")

    def enviar(self, pedido: Pedido) -> None:
        print("Pedido finalizado")

    def entregar(self, pedido: Pedido) -> None:
        print("Pedido ya entregado")

    def cancelar(self, pedido: Pedido) -> None:
        print("No se puede cancelar pedido entregado")


class EstadoCancelado(IEstadoPedido):
    @property
    def nombre(self) -> str:
        return "Cancelado"

    def procesar(self, pedido: Pedido) -> None:
        print("Pedido cancelado")

    def enviar(self, pedido: Pedido) -> None:
        print("Pedido cancelado")

    def entregar(self, pedido: Pedido) -> None:
        print("Pedido cancelado")

    def cancelar(self, pedido: Pedido) -> None:
        print("Pedido ya cancelado")


@dataclass
class Pedido:
    id: str
    cliente: Cliente
    productos: List[ProductoVenta] = field(default_factory=list)
    _estado: IEstadoPedido = field(default_factory=EstadoCreado)

    def set_estado(self, estado: IEstadoPedido) -> None:
        self._estado = estado

    @property
    def estado_actual(self) -> str:
        return self._estado.nombre

    def procesar(self) -> None:
        self._estado.procesar(self)

    def enviar(self) -> None:
        self._estado.enviar(self)

    def entregar(self) -> None:
        self._estado.entregar(self)

    def cancelar(self) -> None:
        self._estado.cancelar(self)


# ============================================================
# PATRÓN 4: STRATEGY - Cálculo de descuentos
# ============================================================

class IEstrategiaDescuento(ABC):
    @property
    @abstractmethod
    def nombre(self) -> str:
        pass

    @abstractmethod
    def calcular_descuento(self, monto: float, cliente: Cliente) -> float:
        pass


class DescuentoPorVolumen(IEstrategiaDescuento):
    @property
    def nombre(self) -> str:
        return "Descuento por Volumen"

    def calcular_descuento(self, monto: float, cliente: Cliente) -> float:
        if monto > 1_000_000:
            return monto * 0.15
        elif monto > 500_000:
            return monto * 0.10
        elif monto > 100_000:
            return monto * 0.05
        return 0.0


class DescuentoClienteFrecuente(IEstrategiaDescuento):
    @property
    def nombre(self) -> str:
        return "Descuento Cliente Frecuente"

    def calcular_descuento(self, monto: float, cliente: Cliente) -> float:
        if cliente.compras_historicas > 50:
            return monto * 0.20
        elif cliente.compras_historicas > 20:
            return monto * 0.12
        elif cliente.compras_historicas > 5:
            return monto * 0.05
        return 0.0


class DescuentoTemporada(IEstrategiaDescuento):
    def __init__(self, inicio: datetime, fin: datetime, porcentaje: float) -> None:
        self._inicio = inicio
        self._fin = fin
        self._porcentaje = porcentaje

    @property
    def nombre(self) -> str:
        return "Descuento de Temporada"

    def calcular_descuento(self, monto: float, cliente: Cliente) -> float:
        if self._inicio <= datetime.now() <= self._fin:
            return monto * self._porcentaje
        return 0.0


class SinDescuento(IEstrategiaDescuento):
    @property
    def nombre(self) -> str:
        return "Sin Descuento"

    def calcular_descuento(self, monto: float, cliente: Cliente) -> float:
        return 0.0


class CalculadorPrecio:
    def __init__(self) -> None:
        self._estrategia: IEstrategiaDescuento = SinDescuento()

    def set_estrategia(self, estrategia: IEstrategiaDescuento) -> None:
        self._estrategia = estrategia

    def calcular_precio_final(self, monto: float, cliente: Cliente) -> float:
        descuento = self._estrategia.calcular_descuento(monto, cliente)
        print(f"Aplicando: {self._estrategia.nombre} - Descuento: ${descuento:,.2f}")
        return monto - descuento


# ============================================================
# SERVICIOS DE DOMINIO
# ============================================================

class BodegaService:
    def __init__(self) -> None:
        self._productos: Dict[str, Producto] = {}

    def agregar_producto(self, producto: Producto) -> None:
        self._productos[producto.id] = producto

    def verificar_stock(self, producto_id: str) -> int:
        prod = self._productos.get(producto_id)
        return prod.stock if prod else 0

    def reservar_producto(self, producto_id: str, cantidad: int) -> bool:
        prod = self._productos.get(producto_id)
        if prod and prod.stock >= cantidad:
            return True
        return False

    def reducir_stock(self, producto_id: str, cantidad: int) -> None:
        prod = self._productos.get(producto_id)
        if prod:
            prod.stock -= cantidad


class ClienteService:
    def __init__(self) -> None:
        self._clientes: Dict[str, Cliente] = {}

    def agregar_cliente(self, cliente: Cliente) -> None:
        self._clientes[cliente.id] = cliente

    def obtener_cliente(self, cliente_id: str) -> Optional[Cliente]:
        return self._clientes.get(cliente_id)

    def validar_credito(self, cliente_id: str) -> bool:
        return cliente_id in self._clientes

    def obtener_clientes_activos(self) -> List[Cliente]:
        return list(self._clientes.values())


class PedidoService:
    def __init__(self) -> None:
        self._contador: int = 0

    def crear_pedido(self, cliente: Cliente, productos: List[ProductoVenta]) -> Pedido:
        self._contador += 1
        return Pedido(id=f"PED-{self._contador:04d}", cliente=cliente, productos=productos)


class ProveedorService:
    def solicitar_reabastecimiento(self, productos: List[ProductoVenta]) -> None:
        for prod in productos:
            print(f"[Proveedor] Solicitando reabastecimiento: {prod.producto_id}")


# ============================================================
# PATRÓN 5: FACADE - Interfaz unificada
# ============================================================

class VentasFacade:
    def __init__(self, event_manager: EventManager) -> None:
        self._bodega = BodegaService()
        self._clientes = ClienteService()
        self._pedidos = PedidoService()
        self._calculador = CalculadorPrecio()
        self._eventos = event_manager
        self._auth = AutorizacionManager.get_instancia()

    @property
    def bodega(self) -> BodegaService:
        return self._bodega

    @property
    def clientes(self) -> ClienteService:
        return self._clientes

    def set_estrategia_descuento(self, estrategia: IEstrategiaDescuento) -> None:
        self._calculador.set_estrategia(estrategia)

    def realizar_venta(
        self, vendedor_id: str, cliente_id: str, productos: List[ProductoVenta]
    ) -> Optional[Venta]:
        # 1. Validar vendedor autorizado (Singleton)
        if not self._auth.esta_autorizado(vendedor_id):
            print("Error: Vendedor no autorizado")
            return None

        # 2. Validar cliente
        cliente = self._clientes.obtener_cliente(cliente_id)
        if not cliente or not self._clientes.validar_credito(cliente_id):
            print("Error: Cliente no válido o sin crédito")
            return None

        # 3. Verificar stock
        for prod in productos:
            stock = self._bodega.verificar_stock(prod.producto_id)
            if stock < prod.cantidad:
                print(f"Error: Stock insuficiente para {prod.producto_id}")
                return None

        # 4. Reservar productos
        for prod in productos:
            self._bodega.reservar_producto(prod.producto_id, prod.cantidad)

        # 5. Calcular total con descuento (Strategy)
        subtotal = sum(p.precio_unitario * p.cantidad for p in productos)
        total = self._calculador.calcular_precio_final(subtotal, cliente)

        # 6. Crear pedido (State)
        pedido = self._pedidos.crear_pedido(cliente, productos)
        print(f"Pedido creado: {pedido.id} - Estado: {pedido.estado_actual}")

        # 7. Notificar a observadores (Observer)
        self._eventos.notificar(EventoVenta(
            tipo=TipoEvento.VENTA_REALIZADA,
            pedido_id=pedido.id,
            productos=productos
        ))

        return Venta(pedido_id=pedido.id, cliente=cliente, fecha=datetime.now(), total=total)


# ============================================================
# MÓDULO RRHH
# ============================================================

class RecursosHumanos:
    def __init__(self) -> None:
        self._auth = AutorizacionManager.get_instancia()

    def registrar_vendedor(self, vendedor: Vendedor) -> None:
        self._auth.autorizar_vendedor(vendedor)

    def desactivar_vendedor(self, vendedor_id: str) -> None:
        self._auth.revocar_autorizacion(vendedor_id)


# ============================================================
# EJEMPLO DE USO
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("SISTEMA POLIMARKET - DEMOSTRACIÓN DE PATRONES GOF")
    print("=" * 60)

    # Configurar sistema de eventos (Observer)
    event_manager = EventManager()
    proveedor_service = ProveedorService()
    
    # Crear Facade
    facade = VentasFacade(event_manager)
    
    # Suscribir observadores
    event_manager.suscribir(BodegaObserver(facade.bodega))
    event_manager.suscribir(EntregasObserver())
    event_manager.suscribir(ProveedoresObserver(proveedor_service))

    # RRHH autoriza vendedor (Singleton)
    print("\n[1] AUTORIZANDO VENDEDOR (Singleton)")
    rrhh = RecursosHumanos()
    vendedor = Vendedor(id="V001", nombre="Juan Pérez", documento="123456")
    rrhh.registrar_vendedor(vendedor)

    # Configurar datos de prueba
    print("\n[2] CONFIGURANDO DATOS")
    facade.clientes.agregar_cliente(Cliente(id="C001", nombre="María García", compras_historicas=25))
    facade.bodega.agregar_producto(Producto(id="P001", nombre="Laptop", precio=2500000, stock=10))
    facade.bodega.agregar_producto(Producto(id="P002", nombre="Mouse", precio=50000, stock=50))

    # Configurar estrategia de descuento (Strategy)
    print("\n[3] CONFIGURANDO ESTRATEGIA DE DESCUENTO (Strategy)")
    facade.set_estrategia_descuento(DescuentoClienteFrecuente())

    # Realizar venta (Facade + Observer)
    print("\n[4] REALIZANDO VENTA (Facade + Observer)")
    productos = [
        ProductoVenta(producto_id="P001", cantidad=2, precio_unitario=2500000),
        ProductoVenta(producto_id="P002", cantidad=5, precio_unitario=50000)
    ]
    venta = facade.realizar_venta("V001", "C001", productos)

    if venta:
        print(f"\n✓ Venta completada: {venta.pedido_id}")
        print(f"  Total: ${venta.total:,.2f}")

    # Demostrar State
    print("\n[5] CICLO DE VIDA DEL PEDIDO (State)")
    pedido = Pedido(id="PED-TEST", cliente=Cliente(id="C001", nombre="Test", compras_historicas=0))
    print(f"Estado inicial: {pedido.estado_actual}")
    pedido.procesar()
    print(f"Estado: {pedido.estado_actual}")
    pedido.enviar()
    print(f"Estado: {pedido.estado_actual}")
    pedido.entregar()
    print(f"Estado: {pedido.estado_actual}")

    print("\n" + "=" * 60)
    print("FIN DE LA DEMOSTRACIÓN")
    print("=" * 60)
