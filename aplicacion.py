class SistemaSCHOS:
    def __init__(self):
        self.usuarios = {}
        self.aulas = {}
        self.asignaturas = {}
        self.niveles = {}
        self.periodo = None
        self.periodos_inhabilitados = {}
        self.candidatos_docente = {}
        # La persistencia lo asigna para crear el archivo de cada periodo nuevo.
        self.al_establecer_periodo = None

        self.siguientes_ids = {
            "usuario": 1,
            "asignacion": 1,
            "horario": 1,
            "matricula": 1,
        }

    def nuevo_id(self, entidad):
        if entidad not in self.siguientes_ids:
            raise ValueError("Tipo de entidad no válido.")

        identificador = self.siguientes_ids[entidad]
        self.siguientes_ids[entidad] += 1
        return identificador

    def establecer_candidatos_docente(self, codigo_asignatura, ids_docentes):
        """Guarda docentes explícitamente habilitados para una asignatura."""
        from modelos.usuarios.docente import Docente

        if not isinstance(codigo_asignatura, str) or not codigo_asignatura.strip():
            raise ValueError("El código de asignatura es obligatorio.")
        codigo = codigo_asignatura.strip().upper()
        if codigo not in self.asignaturas:
            raise ValueError(f"La asignatura {codigo} no está registrada.")
        if isinstance(ids_docentes, (str, bytes)):
            raise ValueError("Los docentes candidatos deben indicarse por ID.")
        try:
            ids = list(ids_docentes)
        except TypeError as error:
            raise ValueError("Los docentes candidatos deben indicarse por ID.") from error
        if any(type(identificador) is not int or identificador <= 0 for identificador in ids):
            raise ValueError("Cada ID de docente candidato debe ser un entero positivo.")
        if len(ids) != len(set(ids)):
            raise ValueError("No se puede repetir un docente candidato.")
        for identificador in ids:
            if not isinstance(self.usuarios.get(identificador), Docente):
                raise ValueError(f"El ID {identificador} no corresponde a un docente registrado.")
        if ids:
            self.candidatos_docente[codigo] = tuple(ids)
        else:
            self.candidatos_docente.pop(codigo, None)

    def registrar_usuario(self, usuario):
        if usuario.id in self.usuarios:
            raise ValueError("Ya existe un usuario con ese ID.")

        correo = usuario.correo.strip().lower()

        for registrado in self.usuarios.values():
            if registrado.correo.strip().lower() == correo:
                raise ValueError("Ya existe un usuario con ese correo.")

        self.usuarios[usuario.id] = usuario

    def registrar_aula(self, aula):
        codigo = aula.codigo_aula.strip().upper()

        if codigo in self.aulas:
            raise ValueError("Ya existe un aula con ese código.")

        self.aulas[codigo] = aula

    def registrar_asignatura(self, asignatura):
        codigo = asignatura.codigo.strip().upper()

        if codigo in self.asignaturas:
            raise ValueError("Ya existe una asignatura con ese código.")

        self.asignaturas[codigo] = asignatura

    def registrar_nivel(self, nivel):
        if nivel.numero in self.niveles:
            raise ValueError("Ya existe un nivel con ese número.")

        self.niveles[nivel.numero] = nivel

    def esta_inhabilitado(self, codigo):
        """True si el código corresponde a un periodo inhabilitado."""
        return str(codigo).strip().upper() in self.periodos_inhabilitados

    def registrar_periodo_inhabilitado(self, inhabilitado):
        clave = inhabilitado.clave
        if clave in self.periodos_inhabilitados:
            raise ValueError("Ya existe un periodo inhabilitado con ese código.")
        if self.periodo is not None and self.periodo.codigo.strip().upper() == clave:
            raise ValueError("El periodo activo no puede figurar también como inhabilitado.")
        self.periodos_inhabilitados[clave] = inhabilitado

    def establecer_periodo(self, periodo):
        if self.periodo is not None:
            raise ValueError("Ya se ha establecido un periodo académico.")
        if self.esta_inhabilitado(periodo.codigo):
            raise ValueError(
                f"El periodo {periodo.codigo} está inhabilitado y no puede volver a utilizarse."
            )

        self.periodo = periodo
        if self.al_establecer_periodo is not None:
            try:
                self.al_establecer_periodo(self, periodo)
            except Exception:
                self.periodo = None
                raise