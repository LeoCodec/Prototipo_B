"""Contextual, keyboard-accessible help for the server panel."""
from tkinter import ttk, messagebox

HELP = {
    'Encender servidor': 'Inicia el modo local, solo para esta computadora. Úselo para crear la primera cuenta o trabajar sin red.',
    'Detener servidor': 'Cierra el acceso de todos los equipos. Termine y guarde los formularios antes de detenerlo.',
    'Abrir sistema socioeconómico': 'Abre el sistema en el navegador. Inicie sesión con su cuenta personal.',
    'Administrar usuarios': 'Permite al responsable gestionar cuentas y su estado. No comparta contraseñas.',
    'Invitar practicante': 'Genera una invitación temporal para que una persona autorizada cree su propia cuenta.',
    'Asignar expedientes': 'El responsable asigna expedientes a los practicantes según sus permisos.',
    'Seguridad institucional': 'Consulta la información de seguridad y auditoría disponible para el responsable.',
    'Crear respaldo cifrado': 'Crea una copia protegida con una frase de respaldo. Detenga antes el servidor y guarde la frase aparte.',
    'Verificar respaldo': 'Comprueba autenticidad y contenido del respaldo con su frase, sin activar una restauración.',
    'Restaurar en carpeta nueva': 'Recupera una copia en otra carpeta sin sobrescribir el almacenamiento activo.',
    'Consultar almacenamiento': 'Muestra el espacio utilizado, disponible y la ubicación del almacenamiento privado.',
    'Ayuda y seguridad': 'Recomendaciones para cuentas, respaldos y acceso compartido.',
    'Consultar red local': 'Muestra las interfaces y la dirección activa. Use la dirección HTTPS indicada para entrar desde equipos autorizados.',
    'Encender en red (HTTPS)': 'Inicia el acceso cifrado para la red privada configurada. La primera vez requiere una cuenta responsable y configurar la red.',
    'Configurar red HTTPS': 'Con el servidor detenido, selecciona la red física, las IP autorizadas, el nombre privado y el puerto. Windows puede solicitar permisos.',
    'Exportar conexión y certificado': 'Entrega un archivo de conexión y un certificado raíz público. Confirme su SHA-256 por separado. Nunca comparta la clave privada.',
    'Ver diagnóstico de arranque': 'Abre la carpeta de registros técnicos para soporte. No comparta registros públicamente.',
    'Cambiar modo de este equipo': 'Permite volver a elegir servidor o practicante al siguiente inicio. No elimina los datos existentes.',
}


def attach_panel_help(frame, root):
    children = list(frame.winfo_children())
    frame.columnconfigure(0, weight=1)
    frame.columnconfigure(1, weight=0)
    frame.columnconfigure(2, weight=1)
    frame.columnconfigure(3, weight=0)
    for child in children:
        info = child.grid_info()
        if not info: continue
        col, span, row = int(info['column']), int(info['columnspan']), int(info['row'])
        label = str(child.cget('text')) if isinstance(child, ttk.Button) else ''
        if label in HELP:
            child.grid_configure(column=2*col, columnspan=2*span-1)
            ttk.Button(frame, text='ⓘ', width=3,
                command=lambda t=label: messagebox.showinfo(t, HELP[t], parent=root)
            ).grid(row=row, column=2*(col+span)-1, padx=(0,3), pady=4, sticky='ns')
        else:
            child.grid_configure(column=2*col, columnspan=2*span)
