"""Seed parcial da Moto Rápida (T-127): o que não depende do financeiro da T-017.

Cria, pelos serviços de domínio e de forma idempotente (cada passo confere o que já existe):
empresa com subdomínio, Filial Centro, uma pessoa por perfil, as 86 motos e carros com os preços
de cada um, os clientes e as 42 locações abertas de 07 out 2026 (LOC-2836 pela confirmação de
verdade). O financeiro de 07 out (caixa, despesas, caução) vem de `seed/financeiro.py` (T-019).
"""

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from django.db import transaction
from django_tenants.utils import get_public_schema_name, schema_context, tenant_context

from apps.contas import services as contas_services
from apps.contas.dois_fatores import confirmar_autenticador, novo_autenticador
from apps.contas.models import (
    Autenticador,
    Convite,
    FuncaoPlataforma,
    Perfil,
    StatusUsuario,
    Usuario,
)
from apps.contratos import prontos
from apps.contratos import services as contratos_services
from apps.contratos.models import ModeloContrato
from apps.filiais import services as filiais_services
from apps.filiais.models import Filial
from apps.financeiro import services as financeiro_services
from apps.financeiro.models import Caixa, ContaReceber, StatusConta
from apps.importacao.models import Importacao, OrigemImportacao, StatusImportacao, TipoImportacao
from apps.locacoes.models import Locacao
from apps.plataforma.models import Empresa, FaturaAssinatura, Plano, TipoFatura
from apps.plataforma.services import (
    Administrador,
    criar_empresa,
    fotografar_mes,
    gerar_fatura_do_periodo,
    marcar_faturas_atrasadas,
    pagar_fatura,
    processar_webhook_fatura,
    recalcular_uso,
    registrar_passo_implantacao,
    registrar_webhook_principal,
    virar_estado_da_empresa,
)
from apps.veiculos import services as veiculos_services
from apps.veiculos.models import Veiculo
from integracoes.pagamentos import provedor
from integracoes.pagamentos.falso import PagamentosFalso, simular_pagamento

from . import avisos_da_equipe, carteira, estoque, fotos, frota, precos, vitrine
from . import financeiro as financeiro_do_seed
from .ator import como
from .relogio import FUSO, RelogioDoSeed

SUBDOMINIO = "motorapida"
CNPJ = "12.345.678/0001-95"
SENHA_DEV = "giro-dev-2026"
# Semente fixa do autenticador (hex de 20 bytes): `seed_moto_rapida --codigo <e-mail>` mostra o
# código de agora. Só para desenvolvimento.
CHAVE_2FA = "67" * 20
INICIO = "2026-10-07 07:00"
PERFIS_COM_2FA = {Perfil.ADMINISTRADOR, Perfil.FINANCEIRO}

# nome → (e-mail, perfil). A Mariana nasce com a empresa; as outras são convidadas por ela.
PESSOAS = {
    "Mariana Costa": ("mariana@motorapida.com.br", Perfil.ADMINISTRADOR),
    "Rodrigo Pinheiro": ("rodrigo@motorapida.com.br", Perfil.GERENTE),
    "Bruna Alves": ("bruna@motorapida.com.br", Perfil.VENDEDOR),
    "João Silva": ("joao@motorapida.com.br", Perfil.VISTORIADOR),
    "Lúcia Freitas": ("lucia@motorapida.com.br", Perfil.FINANCEIRO),
}
CENTRO: dict[str, Any] = {
    "nome": "Filial Centro",
    "nome_curto": "Centro",
    "matriz": False,
    "cnpj": CNPJ,
    "endereco": {
        "cep": "60325-000",
        "logradouro": "Av. Bezerra de Menezes",
        "numero": "1200",
        "complemento": None,
        "bairro": "São Gerardo",
        "cidade": "Fortaleza",
        "uf": "CE",
    },
    "contato": {"telefone": "8532123344", "whatsapp": None, "email": "centro@motorapida.com.br"},
    "horario": {
        **{
            dia: [{"abre": "08:00", "fecha": "18:00"}]
            for dia in ("seg", "ter", "qua", "qui", "sex")
        },
        "sab": [{"abre": "08:00", "fecha": "12:00"}],
        "dom": [],
    },
}


# Equipe da plataforma Giro (schema público): o dono, com 2 etapas (PLT-08, PLT-09).
DONO_DA_PLATAFORMA = ("Dono Giro", "dono@giro.example")
# Empresas fictícias para o painel da plataforma (PLT-01, PLT-02, PLT-10). subdomínio →
# (nome, início do teste, vencimentos das mensalidades pagas). O estado de cada uma sai da
# história, não é gravado: o seed anda os dias até 07 out pelos mesmos serviços das tarefas
# diárias (gerar a fatura, atrasar, virar o estado) e dá a baixa pelo webhook (T-138, PLT-14).
# O teste dura 14 dias e a 1ª fatura vence no dia seguinte ao fim dele (PLT-01).
# - Pedalada (Essencial): faturas de 17 ago e 17 set pagas, a de 17 out nasce em 12 out: `ativa`.
# - Roda Vida (Profissional): faturas de 01 ago e 01 set pagas, a de 01 out sem pagamento:
#   `inadimplente` desde 02 out (o D+15 cai em 16 out).
# - Vento Sul e Estrada Fácil: ainda no teste em 07 out, só com a conta e a filial.
# Pausada e cancelada não entram no seed (o painel da leva 1 não as mostra).
OUTRAS_EMPRESAS: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "pedalada": ("Pedalada Motos", "2026-08-02", ("2026-08-17", "2026-09-17")),
    "rodavida": ("Roda Vida Locações", "2026-07-17", ("2026-08-01", "2026-09-01")),
    "ventosul": ("Vento Sul Veículos", "2026-10-02", ()),
    "estradafacil": ("Estrada Fácil Aluguel", "2026-09-30", ()),
}


def _cnpj_ficticio(base: int) -> str:
    digitos = [int(d) for d in f"{base:08d}0001"]
    for _ in range(2):
        pesos = [(len(digitos) - i - 1) % 8 + 2 for i in range(len(digitos))]
        soma = sum(d * p for d, p in zip(digitos, pesos, strict=True))
        resto = soma % 11
        digitos.append(0 if resto < 2 else 11 - resto)
    texto = "".join(map(str, digitos))
    return f"{texto[:2]}.{texto[2:5]}.{texto[5:8]}/{texto[8:12]}-{texto[12:]}"


def _dono_da_plataforma(criado: list[str]) -> None:
    """Usuário da plataforma no schema público, com a função Dono e 2 etapas confirmadas."""
    nome, email = DONO_DA_PLATAFORMA
    with schema_context(get_public_schema_name()):
        if Usuario.objects.filter(email=email).exists():
            return
        with transaction.atomic():
            usuario, _ = contas_services.convidar_equipe_plataforma(
                email, FuncaoPlataforma.DONO, nome
            )
            _ativar(usuario)
        criado.append("dono da plataforma")


# Equipe da plataforma (linha "Pessoas" dos dados de referência): a Larissa fica com o convite
# pendente.
EQUIPE_DA_PLATAFORMA = (
    ("Diego Santos", "diego@giro.example", FuncaoPlataforma.SUPORTE, True),
    ("Paula Andrade", "paula@giro.example", FuncaoPlataforma.FINANCEIRO, True),
    ("Caio Ribeiro", "caio@giro.example", FuncaoPlataforma.SUCESSO, True),
    ("Larissa Melo", "larissa@giro.example", FuncaoPlataforma.SUPORTE, False),
)


def _equipe_da_plataforma(criado: list[str]) -> None:
    with schema_context(get_public_schema_name()):
        for nome, email, funcao, ativa in EQUIPE_DA_PLATAFORMA:
            if Usuario.objects.filter(email=email).exists():
                continue
            with transaction.atomic():
                usuario, _ = contas_services.convidar_equipe_plataforma(email, funcao, nome)
                if ativa:
                    _ativar(usuario)
            criado.append(f"equipe {nome.split()[0]}")


def _dar_baixa(empresa: Empresa, vencimento: date) -> None:
    """A baixa da mensalidade que vence em `vencimento`, como na produção: a cobrança nasce no
    parceiro (falso, no desenvolvimento), é paga lá e o aviso da conta principal baixa a fatura
    pelo serviço (PLT-14). Quem leva a empresa a `ativa` ao pagar é a própria baixa (PLT-02)."""
    if not isinstance(provedor(), PagamentosFalso):
        raise RuntimeError("O seed das empresas da plataforma só roda com o parceiro falso.")
    with schema_context(get_public_schema_name()):
        fatura = FaturaAssinatura.objects.get(
            empresa=empresa, tipo=TipoFatura.MENSALIDADE, vencimento=vencimento
        )
    fatura = pagar_fatura(empresa, fatura.codigo, "boleto")
    corpo = simular_pagamento(str(fatura.cobranca_externa_id), evento_id=f"evt_seed_{fatura.pk}")
    evento = PagamentosFalso().validar_webhook({}, json.dumps(corpo).encode())
    aviso = registrar_webhook_principal(evento, corpo) if evento is not None else None
    resultado = processar_webhook_fatura(aviso.pk) if aviso is not None else "sem_aviso"
    if resultado != "baixada":
        raise RuntimeError(f"A baixa da {fatura.codigo} de {empresa.subdominio}: {resultado}.")


def _andar_os_dias(
    empresa: Empresa, relogio: RelogioDoSeed, de: date, pagas: tuple[str, ...]
) -> None:
    """Os dias de `de` até 07 out, como as tarefas diárias: a virada das 00:05 (faturas
    atrasadas e estado da empresa), a geração das 06:00 e, no dia do vencimento, a baixa das
    faturas que o caso diz que foram pagas."""
    ate = date.fromisoformat(INICIO[:10])
    dia = de
    while dia <= ate:
        relogio.em(f"{dia.isoformat()} 00:05")
        marcar_faturas_atrasadas(dia)
        virar_estado_da_empresa(empresa.pk, dia)
        relogio.em(f"{dia.isoformat()} 06:00")
        gerar_fatura_do_periodo(empresa.pk, dia)
        if dia.isoformat() in pagas:
            relogio.em(f"{dia.isoformat()} 10:00")
            _dar_baixa(empresa, dia)
        dia += timedelta(days=1)


def _outras_empresas(relogio: RelogioDoSeed, criado: list[str]) -> None:
    """4 empresas pequenas (empresa, administrador e uma filial) com a assinatura que a história
    de `OUTRAS_EMPRESAS` produz até 07 out."""
    for numero, (subdominio, (nome, inicio, pagas)) in enumerate(OUTRAS_EMPRESAS.items(), 1):
        with schema_context(get_public_schema_name()):
            if Empresa.objects.filter(subdominio=subdominio).exists():
                _cliente_desde(subdominio, f"{inicio} 09:00")
                continue
        with transaction.atomic():
            relogio.em(f"{inicio} 09:00")
            email = f"admin@{subdominio}.example"
            empresa = criar_empresa(
                razao_social=f"{nome} Ltda",
                nome_exibicao=nome,
                cnpj=_cnpj_ficticio(30000000 + numero * 1111),
                subdominio=subdominio,
                plano=Plano.objects.get(nome="Essencial" if numero % 2 else "Profissional"),
                administrador=Administrador(nome=f"Admin {nome.split()[0]}", email=email),
                cidade="Fortaleza",
                uf="CE",
            )
            with tenant_context(empresa):
                administrador = Usuario.objects.get(email=email)
                _ativar(administrador)
                filiais_services.criar_filial(
                    {**CENTRO, "nome": "Filial Matriz", "cnpj": None}, administrador
                )
            _andar_os_dias(empresa, relogio, date.fromisoformat(inicio), pagas)
        _cliente_desde(subdominio, f"{inicio} 09:00")
        criado.append(f"empresa {subdominio}")


def _cliente_desde(subdominio: str, quando: str) -> None:
    """`criado_em` é `auto_now_add` (hora real): a empresa do seed passa a ter nascido no dia do
    relógio do seed, o "Cliente desde" do painel (T-525). Idempotente: acerta também a base que
    o seed antigo criou com a data real."""
    with schema_context(get_public_schema_name()):
        Empresa.objects.filter(subdominio=subdominio).update(
            criado_em=datetime.fromisoformat(quando).replace(tzinfo=FUSO)
        )


@dataclass
class Resultado:
    empresa: Empresa
    criado: list[str]
    existente: list[str]


def _autenticador_fixo(usuario: Usuario) -> None:
    dispositivo = novo_autenticador(usuario)
    dispositivo.definir_chave(CHAVE_2FA)
    dispositivo.save()
    confirmar_autenticador(dispositivo)


def _ativar(usuario: Usuario) -> None:
    """Convite aceito com a senha de desenvolvimento e, nos perfis que exigem, 2 etapas
    confirmadas (USR-01, USR-02). O token em claro só existe na criação: o seed gera outro."""
    convite = Convite.objects.filter(usuario=usuario, aceito_em__isnull=True).latest("criado_em")
    token = contas_services.renovar_token(convite)
    contas_services.aceitar_convite(token, SENHA_DEV, usuario.nome)
    if usuario.funcao_plataforma or usuario.perfil in PERFIS_COM_2FA:
        _autenticador_fixo(usuario)
    contas_services.ativar_depois_do_2fa(usuario)
    usuario.refresh_from_db()


def _empresa(relogio: RelogioDoSeed, criado: list[str], existente: list[str]) -> Empresa:
    empresa = Empresa.objects.filter(subdominio=SUBDOMINIO).first()
    if empresa is not None:
        existente.append("empresa")
        return empresa  # type: ignore[no-any-return]
    relogio.em(INICIO)
    nome, (email, _) = next(iter(PESSOAS.items()))
    empresa = criar_empresa(
        razao_social="Moto Rápida Locações Ltda",
        nome_exibicao="Moto Rápida",
        cnpj=CNPJ,
        subdominio=SUBDOMINIO,
        plano=Plano.objects.get(nome="Profissional"),
        administrador=Administrador(nome=nome, email=email),
        cidade="Fortaleza",
        uf="CE",
    )
    criado.append("empresa")
    return empresa


# "Meu perfil da Mariana em 07 out" (`dados-de-teste.md`): a atividade dela traz "Ontem, {hora} ·
# convidou João Silva", o convite de 06 out (achado 4 da conferência da T-538).
CONVITE_DO_JOAO = "2026-10-06 16:20"


def _pessoas(
    mariana: Usuario, centro: Filial, criado: list[str], relogio: RelogioDoSeed
) -> dict[str, Usuario]:
    pessoas = {"Mariana Costa": mariana}
    for nome, (email, perfil) in list(PESSOAS.items())[1:]:
        usuario = Usuario.objects.filter(email=email).first()
        if usuario is None:
            if nome == "João Silva":
                volta = relogio.agora
                relogio.em(CONVITE_DO_JOAO)
                with como(mariana):
                    usuario = contas_services.convidar(
                        email=email, perfil=perfil, filiais=[centro.pk], nome=nome, por=mariana
                    )
                _ativar(usuario)
                relogio.em(volta.isoformat())
            else:
                usuario = contas_services.convidar(
                    email=email, perfil=perfil, filiais=[centro.pk], nome=nome, por=mariana
                )
                _ativar(usuario)
            criado.append(nome)
        pessoas[nome] = usuario
    return pessoas


# Meu perfil (T-538, `dados-de-teste.md`): a forma de tratamento que cada pessoa escolheu.
FORMAS_DE_TRATAMENTO = {
    "Mariana Costa": "feminino",
    "Rodrigo Pinheiro": "masculino",
    "Bruna Alves": "feminino",
    "João Silva": "masculino",
    "Lúcia Freitas": "feminino",
}
SENHA_DA_MARIANA_TROCADA_EM = "2026-08-07 10:00"
CELULAR_DA_MARIANA = "85998124410"  # (85) 99812-4410, fictício (CA-538-04)


def _meu_perfil(pessoas: dict[str, Usuario], criado: list[str]) -> None:
    """Forma de tratamento de todos e, da Mariana, o apelido e a senha trocada em 07 ago (USR-11,
    USR-13). Só na primeira vez (forma ainda vazia): o que a pessoa mudar depois fica."""
    mudou = False
    for nome, forma in FORMAS_DE_TRATAMENTO.items():
        usuario = pessoas[nome]
        if usuario.forma_de_tratamento:
            continue
        campos: dict[str, Any] = {"forma_de_tratamento": forma}
        if nome == "Mariana Costa":
            campos["apelido"] = "Mariana"
            campos["celular"] = CELULAR_DA_MARIANA
            campos["senha_trocada_em"] = datetime.fromisoformat(
                SENHA_DA_MARIANA_TROCADA_EM
            ).replace(tzinfo=FUSO)
        Usuario.objects.filter(pk=usuario.pk).update(**campos)
        usuario.refresh_from_db()
        mudou = True
    if mudou:
        criado.append("meu perfil")


def semear() -> Resultado:
    criado: list[str] = []
    existente: list[str] = []
    with RelogioDoSeed(INICIO) as relogio:
        empresa = _empresa(relogio, criado, existente)
        _cliente_desde(SUBDOMINIO, INICIO)
        with tenant_context(empresa):
            with transaction.atomic():
                mariana = Usuario.objects.get(email=PESSOAS["Mariana Costa"][0])
                if mariana.status != StatusUsuario.ATIVO:
                    _ativar(mariana)
                    criado.append("Mariana Costa")
                centro = Filial.objects.filter(nome=CENTRO["nome"]).first()
                if centro is None:
                    centro = filiais_services.criar_filial(CENTRO, mariana)
                    criado.append("filial")
                pessoas = _pessoas(mariana, centro, criado, relogio)
                _meu_perfil(pessoas, criado)
            carregar_negocio(empresa, centro, pessoas, relogio, criado, existente)
        # O resumo do painel com as locações do seed (`locacoes_total`, IMP-05, T-525).
        recalcular_uso(empresa)
    with RelogioDoSeed(INICIO) as relogio:
        _dono_da_plataforma(criado)
        _equipe_da_plataforma(criado)
        _outras_empresas(relogio, criado)
        # A foto do início do mês da PLT-10 (ADR 0046, item 4), para a taxa de cancelamento: a de
        # 01 out dos dados de teste. O relógio volta a 07 out porque, na 1ª rodada, as outras
        # empresas o deixam em outro dia, e na 2ª, não.
        relogio.em(INICIO)
        if fotografar_mes()[1]:
            criado.append("foto do mês da plataforma")
        avisos_da_equipe.carregar(criado)  # o sino do painel com avisos (PLT-23, T-539)
    return Resultado(empresa, criado, existente)


def carregar_negocio(
    empresa: Empresa,
    centro: Filial,
    pessoas: dict[str, Usuario],
    relogio: RelogioDoSeed,
    criado: list[str],
    existente: list[str],
) -> None:
    """Os dados de negócio da Moto Rápida (frota, carteira, configuração, financeiro, fotos), no
    schema da empresa já ativo. `pessoas` traz um usuário por nome de `PESSOAS`; a demonstração de
    produção (T-476, `seed/demo.py`) passa o administrador da empresa em todos."""
    if not Veiculo.objects.exists():
        with transaction.atomic():
            base = frota.montar_frota(centro, empresa, relogio)
            criado.append("frota")
            relogio.em("2026-10-07 10:00")
            if not Locacao.objects.exists():
                _publicar_modelo_de_contrato()
                carteira.carregar(
                    base,
                    pessoas["Bruna Alves"],
                    relogio,
                    gerente=pessoas["Rodrigo Pinheiro"],
                    conferencia=True,
                )
                _bloquear_rafael()
                criado.append("locações")
    else:
        existente.append("frota")
        with transaction.atomic():
            if frota.garantir_dados_do_crlv():
                criado.append("dados do CRLV-e do QXA-4B21")
    with transaction.atomic():
        if estoque.garantir_estoque_parado(empresa, centro, pessoas, relogio):
            criado.append("estoque à venda parado")
    with transaction.atomic():
        if precos.garantir_precos_dos_veiculos(empresa, centro, pessoas, relogio):
            criado.append("preços da Pop TBC-5H21 e do QXA-4B21")
    with transaction.atomic():
        # VEI-15 (ADR 0041, item 3, passo 6): o disponível sem plano ligado fica sem preço.
        alinhados = veiculos_services.alinhar_veiculos_sem_preco()
        if alinhados["sem_preco"] or alinhados["com_preco"]:
            criado.append("veículos sem preço alinhados")
    _configuracao()
    with transaction.atomic():
        if _importacao_da_implantacao(pessoas):
            criado.append("importação da frota na implantação")
    if not Caixa.objects.exists():
        with transaction.atomic():
            financeiro_do_seed.carregar(centro, pessoas, relogio)
            criado.append("financeiro")
    with transaction.atomic():
        if financeiro_do_seed.garantir_reembolso_e_pendencia(centro, relogio):
            criado.append("reembolso e pendência do pagamento")
    with transaction.atomic():
        if fotos.garantir_fotos_do_qxa(relogio):
            criado.append("fotos do QXA-4B21")
    with transaction.atomic():
        if vitrine.garantir_vitrine(centro, relogio):
            criado.append("galeria dos veículos à venda e vitrine")


PASSOS_FEITOS_NO_DEV = ("marca", "ramo", "contrato", "recebimentos", "importar", "equipe")


def _configuracao() -> None:
    """Os passos do assistente de implantação (IMP-01): a Moto Rápida já passou por todos, e a
    Mariana entra no painel geral. Os planos especiais saíram com a categoria (ADR 0043): não há
    mais tela nem locação nova que os leia; um banco antigo fica com os seus."""
    for passo in PASSOS_FEITOS_NO_DEV:
        registrar_passo_implantacao(passo)


def _importacao_da_implantacao(pessoas: dict[str, Usuario]) -> bool:
    """IMP-15 (T-542, CA-542-23): a frota veio da planilha no assistente, em 07 out, pela
    Mariana. Fica nas "Importações anteriores" de veículos, sem as linhas (saíram com os 30 dias
    da limpeza) e fora do prazo de desfazer. Só o registro: os veículos são os da frota."""
    if Importacao.objects.filter(tipo=TipoImportacao.VEICULOS).exists():
        return False
    mariana = pessoas.get("Mariana Costa")
    quando = datetime(2026, 10, 7, 10, 0, tzinfo=FUSO)
    Importacao.objects.create(
        tipo=TipoImportacao.VEICULOS,
        status=StatusImportacao.CONCLUIDA,
        origem=OrigemImportacao.IMPLANTACAO,
        arquivo_nome="frota-moto-rapida.xlsx",
        linhas=86,
        importadas=83,
        com_erro=3,
        enviada_por_id=mariana.pk if mariana else None,
        enviada_por_nome=mariana.nome if mariana else "Mariana Costa",
        enviada_em=quando,
        importada_em=quando,
        concluida_em=quando,
        apagar_em=date(2026, 11, 6),
    )
    return True


def _bloquear_rafael() -> None:
    """Caso "Bloqueio" (CLI-05): Rafael Sousa, conta de 12 set, 25 dias de atraso em 07 out. O
    pedido fica gravado na conta, como a régua faz (AUT-03): o desbloqueio manual vale."""
    conta = ContaReceber.objects.get(
        cliente__nome="Rafael Sousa", status=StatusConta.ABERTA, vencimento=date(2026, 9, 12)
    )
    financeiro_services.pedir_bloqueio(conta, 25)


def codigo_de_2fa(email: str) -> str:
    """Código TOTP de agora do autenticador do seed (relógio de verdade)."""
    equipe = {DONO_DA_PLATAFORMA[1], *(e for _, e, _, ativa in EQUIPE_DA_PLATAFORMA if ativa)}
    plataforma = email.strip().lower() in equipe
    empresa = Empresa.objects.get(subdominio=SUBDOMINIO)
    with schema_context(get_public_schema_name()) if plataforma else tenant_context(empresa):
        dispositivo = Autenticador.objects.get(user__email=email.strip().lower(), confirmed=True)
        return f"{dispositivo.totp().token():0{dispositivo.DIGITOS}d}"


def _publicar_modelo_de_contrato() -> None:
    """A locação só se confirma com modelo de contrato publicado (IMP-04)."""
    if not ModeloContrato.objects.filter(publicado=True, finalidade="locacao").exists():
        modelo = contratos_services.criar_de_pronto(None, prontos.PRONTOS[0].chave)
        contratos_services.publicar_modelo(modelo)
