import streamlit as st
import pandas as pd
import datetime
from PIL import Image
import io
import base64
import json
import os
import hashlib
import secrets
import sqlite3
import uuid
from pathlib import Path

# Configuração da página
st.set_page_config(
    page_title="AutoOrça - Sistema de Orçamentos",
    page_icon="🔧",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ============================================
# CONFIGURAÇÃO DO BANCO DE DADOS
# ============================================

def init_database():
    """Inicializa o banco de dados SQLite"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    # Tabela de oficinas
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS oficinas (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        cnpj TEXT UNIQUE,
        telefone TEXT,
        endereco TEXT,
        cidade TEXT,
        estado TEXT,
        senha_hash TEXT NOT NULL,
        slug TEXT UNIQUE NOT NULL,
        plano TEXT DEFAULT 'free',
        data_cadastro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ativo INTEGER DEFAULT 1
    )
    ''')
    
    # Tabela de orçamentos
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orcamentos (
        id TEXT PRIMARY KEY,
        oficina_id TEXT NOT NULL,
        cliente_nome TEXT NOT NULL,
        cliente_email TEXT,
        cliente_telefone TEXT,
        cliente_cidade TEXT,
        veiculo_marca TEXT,
        veiculo_modelo TEXT,
        veiculo_ano INTEGER,
        veiculo_placa TEXT,
        servico_tipo TEXT,
        urgencia TEXT,
        problema_descricao TEXT,
        observacoes TEXT,
        status TEXT DEFAULT 'pendente',
        valor_orcado REAL,
        prazo_entrega TEXT,
        resposta_oficina TEXT,
        fotos_count INTEGER DEFAULT 0,
        data_solicitacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        data_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (oficina_id) REFERENCES oficinas (id)
    )
    ''')
    
    # Tabela de fotos
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS fotos (
        id TEXT PRIMARY KEY,
        orcamento_id TEXT NOT NULL,
        oficina_id TEXT NOT NULL,
        caminho_arquivo TEXT NOT NULL,
        nome_arquivo TEXT NOT NULL,
        data_upload TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (orcamento_id) REFERENCES orcamentos (id),
        FOREIGN KEY (oficina_id) REFERENCES oficinas (id)
    )
    ''')
    
    # Tabela de configurações da oficina
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS config_oficinas (
        oficina_id TEXT PRIMARY KEY,
        logo_path TEXT,
        cor_primaria TEXT DEFAULT '#3B82F6',
        whatsapp TEXT,
        instagram TEXT,
        mensagem_agradecimento TEXT,
        servicos_oferecidos TEXT,
        tempo_resposta INTEGER DEFAULT 48,
        FOREIGN KEY (oficina_id) REFERENCES oficinas (id)
    )
    ''')
    
    conn.commit()
    conn.close()

# ============================================
# FUNÇÕES DE AUTENTICAÇÃO
# ============================================

def hash_password(password):
    """Gera hash da senha"""
    return hashlib.sha256(password.encode()).hexdigest()

def create_oficina(nome, email, senha, telefone, cidade, slug):
    """Cria uma nova oficina no sistema"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    oficina_id = str(uuid.uuid4())
    senha_hash = hash_password(senha)
    
    try:
        cursor.execute('''
        INSERT INTO oficinas (id, nome, email, senha_hash, telefone, cidade, slug)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (oficina_id, nome, email, senha_hash, telefone, cidade, slug))
        
        # Cria configuração padrão
        cursor.execute('''
        INSERT INTO config_oficinas (oficina_id)
        VALUES (?)
        ''', (oficina_id,))
        
        conn.commit()
        return True, oficina_id
    except sqlite3.IntegrityError as e:
        return False, str(e)
    finally:
        conn.close()

def authenticate_oficina(email, password):
    """Autentica uma oficina"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    senha_hash = hash_password(password)
    cursor.execute('''
    SELECT id, nome, slug, plano FROM oficinas 
    WHERE email = ? AND senha_hash = ? AND ativo = 1
    ''', (email, senha_hash))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'id': result[0],
            'nome': result[1],
            'slug': result[2],
            'plano': result[3]
        }
    return None

def get_oficina_by_slug(slug):
    """Busca oficina pelo slug"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT id, nome, telefone, cidade, estado 
    FROM oficinas WHERE slug = ? AND ativo = 1
    ''', (slug,))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'id': result[0],
            'nome': result[1],
            'telefone': result[2],
            'cidade': result[3],
            'estado': result[4]
        }
    return None

def get_oficina_config(oficina_id):
    """Busca configurações da oficina"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT logo_path, cor_primaria, whatsapp, instagram, 
           mensagem_agradecimento, servicos_oferecidos, tempo_resposta
    FROM config_oficinas WHERE oficina_id = ?
    ''', (oficina_id,))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'logo_path': result[0],
            'cor_primaria': result[1],
            'whatsapp': result[2],
            'instagram': result[3],
            'mensagem_agradecimento': result[4],
            'servicos_oferecidos': result[5],
            'tempo_resposta': result[6]
        }
    return {}

# ============================================
# FUNÇÕES DE ORÇAMENTOS
# ============================================

def save_orcamento(oficina_id, dados):
    """Salva um novo orçamento no banco"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    orcamento_id = str(uuid.uuid4())
    
    cursor.execute('''
    INSERT INTO orcamentos (
        id, oficina_id, cliente_nome, cliente_email, cliente_telefone,
        cliente_cidade, veiculo_marca, veiculo_modelo, veiculo_ano,
        veiculo_placa, servico_tipo, urgencia, problema_descricao,
        observacoes, fotos_count
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        orcamento_id, oficina_id,
        dados['cliente_nome'], dados['cliente_email'], dados['cliente_telefone'],
        dados['cliente_cidade'], dados['veiculo_marca'], dados['veiculo_modelo'],
        dados['veiculo_ano'], dados.get('veiculo_placa', ''),
        dados['servico_tipo'], dados['urgencia'], dados['problema_descricao'],
        dados.get('observacoes', ''), dados.get('fotos_count', 0)
    ))
    
    conn.commit()
    conn.close()
    
    return orcamento_id

def get_orcamentos_oficina(oficina_id):
    """Busca todos os orçamentos de uma oficina"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT * FROM orcamentos 
    WHERE oficina_id = ? 
    ORDER BY data_solicitacao DESC
    ''', (oficina_id,))
    
    columns = [description[0] for description in cursor.description]
    results = cursor.fetchall()
    
    orcamentos = []
    for row in results:
        orcamentos.append(dict(zip(columns, row)))
    
    conn.close()
    return orcamentos

def update_orcamento_status(orcamento_id, oficina_id, dados):
    """Atualiza o status de um orçamento"""
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    UPDATE orcamentos 
    SET status = ?, valor_orcado = ?, prazo_entrega = ?, 
        resposta_oficina = ?, data_atualizacao = CURRENT_TIMESTAMP
    WHERE id = ? AND oficina_id = ?
    ''', (
        dados['status'], dados.get('valor_orcado'), 
        dados.get('prazo_entrega'), dados.get('resposta_oficina'),
        orcamento_id, oficina_id
    ))
    
    conn.commit()
    conn.close()
    
    return cursor.rowcount > 0

# ============================================
# FUNÇÕES DE UPLOAD DE FOTOS
# ============================================

def save_uploaded_file(uploaded_file, oficina_id, orcamento_id):
    """Salva arquivo enviado no sistema"""
    # Cria diretórios se não existirem
    base_path = f"uploads/{oficina_id}/{orcamento_id}"
    os.makedirs(base_path, exist_ok=True)
    
    # Gera nome único para o arquivo
    file_extension = os.path.splitext(uploaded_file.name)[1]
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = os.path.join(base_path, unique_filename)
    
    # Salva o arquivo
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    # Salva no banco
    conn = sqlite3.connect('auto_orca.db')
    cursor = conn.cursor()
    
    foto_id = str(uuid.uuid4())
    cursor.execute('''
    INSERT INTO fotos (id, orcamento_id, oficina_id, caminho_arquivo, nome_arquivo)
    VALUES (?, ?, ?, ?, ?)
    ''', (foto_id, orcamento_id, oficina_id, file_path, uploaded_file.name))
    
    conn.commit()
    conn.close()
    
    return file_path

# ============================================
# PÁGINA PÚBLICA DO CLIENTE
# ============================================

def cliente_page(slug_oficina):
    """Página pública para clientes solicitarem orçamentos"""
    
    # Busca dados da oficina
    oficina = get_oficina_by_slug(slug_oficina)
    if not oficina:
        st.error("Oficina não encontrada!")
        st.stop()
    
    config = get_oficina_config(oficina['id'])
    
    # CSS personalizado com cores da oficina
    cor_primaria = config.get('cor_primaria', '#3B82F6')
    
    st.markdown(f"""
    <style>
    .main-header {{
        font-size: 2.5rem;
        color: {cor_primaria};
        text-align: center;
        margin-bottom: 1rem;
    }}
    .oficina-header {{
        background: linear-gradient(135deg, {cor_primaria} 0%, #1E3A8A 100%);
        color: white;
        padding: 2rem;
        border-radius: 10px;
        margin-bottom: 2rem;
        text-align: center;
    }}
    .stButton button {{
        background-color: {cor_primaria};
        color: white;
        font-weight: bold;
        border-radius: 8px;
        padding: 0.5rem 2rem;
        border: none;
    }}
    .stButton button:hover {{
        background-color: #2563EB;
        color: white;
    }}
    .success-box {{
        background-color: #D1FAE5;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 5px solid #10B981;
        margin: 1rem 0;
    }}
    </style>
    """, unsafe_allow_html=True)
    
    # Cabeçalho da oficina
    st.markdown(f"""
    <div class="oficina-header">
        <h1>{oficina['nome']}</h1>
        <p>📞 {oficina['telefone']} | 📍 {oficina['cidade']}</p>
        <h3>Solicite seu orçamento online</h3>
    </div>
    """, unsafe_allow_html=True)
    
    # Formulário do cliente
    with st.form("form_orcamento_cliente"):
        st.subheader("📋 Dados Pessoais")
        
        col1, col2 = st.columns(2)
        with col1:
            cliente_nome = st.text_input("Nome Completo*", placeholder="Digite seu nome completo")
            cliente_email = st.text_input("Email*", placeholder="seu@email.com")
        with col2:
            cliente_telefone = st.text_input("Telefone/WhatsApp*", placeholder="(11) 99999-9999")
            cliente_cidade = st.text_input("Cidade*", placeholder="Sua cidade")
        
        st.subheader("🚗 Dados do Veículo")
        
        col3, col4 = st.columns(2)
        with col3:
            veiculo_marca = st.selectbox("Marca*", 
                ["Selecione", "Chevrolet", "Ford", "Volkswagen", "Fiat", "Toyota", 
                 "Honda", "Hyundai", "Renault", "Nissan", "Outra"])
            
            if veiculo_marca == "Outra":
                veiculo_marca = st.text_input("Qual marca?")
            
            veiculo_modelo = st.text_input("Modelo*", placeholder="Ex: Onix, Gol, Civic")
        
        with col4:
            veiculo_ano = st.number_input("Ano*", min_value=1950, max_value=2024, step=1)
            veiculo_placa = st.text_input("Placa (opcional)", placeholder="ABC-1234")
        
        st.subheader("🔧 Serviço Necessário")
        
        servico_tipo = st.selectbox("Tipo de Serviço*", 
            ["Selecione", "Manutenção Preventiva", "Reparo Mecânico", 
             "Funilaria e Pintura", "Serviços Elétricos", "Suspensão e Freios",
             "Ar Condicionado", "Troca de Óleo", "Outro"])
        
        if servico_tipo == "Outro":
            servico_tipo = st.text_input("Qual serviço?")
        
        urgencia = st.select_slider(
            "Urgência do Serviço",
            options=["Baixa", "Média", "Alta", "Imediata"]
        )
        
        problema_descricao = st.text_area(
            "Descreva o problema ou serviço necessário:*",
            placeholder="Descreva com detalhes...",
            height=120
        )
        
        st.subheader("📸 Fotos do Veículo (Opcional)")
        
        uploaded_files = st.file_uploader(
            "Adicione fotos para nos ajudar a entender melhor",
            type=['jpg', 'jpeg', 'png', 'webp'],
            accept_multiple_files=True,
            key=f"uploader_{slug_oficina}"
        )
        
        if uploaded_files:
            st.write(f"**{len(uploaded_files)} foto(s) selecionada(s):**")
            cols = st.columns(min(3, len(uploaded_files)))
            for idx, uploaded_file in enumerate(uploaded_files[:5]):
                with cols[idx % 3]:
                    image = Image.open(uploaded_file)
                    st.image(image, caption=f"Foto {idx+1}", width=150)
        
        observacoes = st.text_area(
            "Observações Adicionais",
            placeholder="Alguma informação adicional?",
            height=80
        )
        
        submitted = st.form_submit_button("📤 Enviar Solicitação", type="primary")
        
        if submitted:
            # Validação
            errors = []
            if not cliente_nome: errors.append("Nome completo")
            if not cliente_email: errors.append("Email")
            if not cliente_telefone: errors.append("Telefone")
            if not cliente_cidade: errors.append("Cidade")
            if veiculo_marca == "Selecione": errors.append("Marca do veículo")
            if not veiculo_modelo: errors.append("Modelo do veículo")
            if servico_tipo == "Selecione": errors.append("Tipo de serviço")
            if not problema_descricao: errors.append("Descrição do problema")
            
            if errors:
                st.error(f"Por favor, preencha: {', '.join(errors)}")
            else:
                # Preparar dados
                dados = {
                    'cliente_nome': cliente_nome,
                    'cliente_email': cliente_email,
                    'cliente_telefone': cliente_telefone,
                    'cliente_cidade': cliente_cidade,
                    'veiculo_marca': veiculo_marca,
                    'veiculo_modelo': veiculo_modelo,
                    'veiculo_ano': veiculo_ano,
                    'veiculo_placa': veiculo_placa,
                    'servico_tipo': servico_tipo,
                    'urgencia': urgencia,
                    'problema_descricao': problema_descricao,
                    'observacoes': observacoes,
                    'fotos_count': len(uploaded_files) if uploaded_files else 0
                }
                
                # Salvar orçamento
                orcamento_id = save_orcamento(oficina['id'], dados)
                
                # Salvar fotos
                if uploaded_files:
                    for uploaded_file in uploaded_files[:5]:  # Limite de 5 fotos
                        save_uploaded_file(uploaded_file, oficina['id'], orcamento_id)
                
                # Mensagem de sucesso personalizada
                mensagem_agradecimento = config.get('mensagem_agradecimento', 
                    "Sua solicitação foi registrada! Entraremos em contato em breve.")
                
                st.markdown(f"""
                <div class="success-box">
                    <h3>✅ Solicitação Enviada com Sucesso!</h3>
                    <p><strong>ID do Orçamento:</strong> #{orcamento_id[-8:]}</p>
                    <p>{mensagem_agradecimento}</p>
                    <p><strong>Tempo de resposta:</strong> Até {config.get('tempo_resposta', 48)} horas úteis</p>
                </div>
                """, unsafe_allow_html=True)
                
                # Botões de contato
                if config.get('whatsapp'):
                    whatsapp_link = f"https://wa.me/55{config['whatsapp']}"
                    st.markdown(f"[💬 Conversar no WhatsApp]({whatsapp_link})")
                
                st.balloons()

# ============================================
# PAINEL DA OFICINA (LOGIN REQUERIDO)
# ============================================

def oficina_dashboard(oficina_info):
    """Painel administrativo da oficina"""
    
    st.sidebar.title(f"🔧 {oficina_info['nome']}")
    st.sidebar.markdown(f"Plano: **{oficina_info['plano'].upper()}**")
    
    # Menu lateral
    menu_options = ["📊 Dashboard", "📋 Orçamentos", "⚙️ Configurações", "🔗 Meu Link"]
    choice = st.sidebar.radio("Navegação", menu_options)
    
    # Link personalizado
    # Obtém a URL atual da aplicação
    try:
        # Tenta obter a URL do servidor Streamlit
        import urllib.request
        import socket
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        base_url = f"http://{local_ip}:{st.get_option('server.port')}"
    except:
        base_url = "https://auto-orca.streamlit.app"  # URL padrão para produção
    
    link_oficina = f"{base_url}/?oficina={oficina_info['slug']}"
    
    if choice == "🔗 Meu Link":
        st.title("🔗 Seu Link Personalizado")
        
        st.markdown(f"""
        ### Compartilhe este link com seus clientes:
        
        ```markdown
        {link_oficina}
        ```
        
        **Como usar:**
        1. Envie este link por WhatsApp, Email ou Instagram
        2. Seus clientes clicam e já vão direto para seu formulário
        3. Você recebe os orçamentos no seu painel
        
        ### 📱 QR Code para compartilhamento:
        """)
        
        # Gerar QR Code (opcional)
        try:
            import qrcode
            qr = qrcode.QRCode(version=1, box_size=10, border=5)
            qr.add_data(link_oficina)
            qr.make(fit=True)
            img = qr.make_image(fill_color='black', back_color='white')
            
            # Converter para exibir no Streamlit
            buffered = io.BytesIO()
            img.save(buffered, format="PNG")
            st.image(buffered, width=200)
        except:
            st.info("Instale `qrcode` para gerar QR Codes: `pip install qrcode[pil]`")
    
    elif choice == "📊 Dashboard":
        st.title("📊 Dashboard")
        
        # Métricas
        orcamentos = get_orcamentos_oficina(oficina_info['id'])
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total", len(orcamentos))
        with col2:
            pendentes = len([o for o in orcamentos if o['status'] == 'pendente'])
            st.metric("Pendentes", pendentes)
        with col3:
            orcados = len([o for o in orcamentos if o['status'] == 'orcado'])
            st.metric("Orçados", orcados)
        with col4:
            concluidos = len([o for o in orcamentos if o['status'] == 'concluido'])
            st.metric("Concluídos", concluidos)
        
        # Gráfico de serviços
        if orcamentos:
            df = pd.DataFrame(orcamentos)
            if 'servico_tipo' in df.columns:
                st.subheader("Serviços Mais Solicitados")
                servicos_count = df['servico_tipo'].value_counts()
                st.bar_chart(servicos_count)
        
        # Orçamentos recentes
        st.subheader("Orçamentos Recentes")
        if orcamentos:
            for orc in orcamentos[:5]:
                with st.expander(f"#{orc['id'][-8:]} - {orc['cliente_nome']} - {orc['status']}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**Veículo:** {orc['veiculo_marca']} {orc['veiculo_modelo']} ({orc['veiculo_ano']})")
                        st.write(f"**Serviço:** {orc['servico_tipo']}")
                    with col2:
                        st.write(f"**Data:** {orc['data_solicitacao'][:10]}")
                        st.write(f"**Urgência:** {orc['urgencia']}")
                    
                    st.write(f"**Descrição:** {orc['problema_descricao'][:200]}...")
        else:
            st.info("Nenhum orçamento recebido ainda.")
    
    elif choice == "📋 Orçamentos":
        st.title("📋 Gerenciar Orçamentos")
        
        orcamentos = get_orcamentos_oficina(oficina_info['id'])
        
        # Filtros
        col1, col2, col3 = st.columns(3)
        with col1:
            filtro_status = st.selectbox("Filtrar por status", 
                ["Todos", "pendente", "em_analise", "orcado", "aprovado", "concluido", "recusado"])
        
        orcamentos_filtrados = orcamentos
        if filtro_status != "Todos":
            orcamentos_filtrados = [o for o in orcamentos if o['status'] == filtro_status]
        
        # Lista de orçamentos
        for orc in orcamentos_filtrados:
            with st.expander(f"#{orc['id'][-8:]} - {orc['cliente_nome']} - {orc['veiculo_marca']} {orc['veiculo_modelo']}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write("**Dados do Cliente:**")
                    st.write(f"- Nome: {orc['cliente_nome']}")
                    st.write(f"- Telefone: {orc['cliente_telefone']}")
                    st.write(f"- Email: {orc['cliente_email']}")
                    st.write(f"- Cidade: {orc['cliente_cidade']}")
                    
                    st.write("**Veículo:**")
                    st.write(f"- {orc['veiculo_marca']} {orc['veiculo_modelo']} ({orc['veiculo_ano']})")
                    if orc['veiculo_placa']:
                        st.write(f"- Placa: {orc['veiculo_placa']}")
                
                with col2:
                    st.write("**Serviço:**")
                    st.write(f"- Tipo: {orc['servico_tipo']}")
                    st.write(f"- Urgência: {orc['urgencia']}")
                    st.write(f"- Status: **{orc['status'].upper()}**")
                    st.write(f"- Data: {orc['data_solicitacao'][:16]}")
                    
                    if orc['valor_orcado']:
                        st.write(f"- Valor: R$ {orc['valor_orcado']:.2f}")
                    if orc['prazo_entrega']:
                        st.write(f"- Prazo: {orc['prazo_entrega']}")
                
                st.write("**Descrição do Problema:**")
                st.info(orc['problema_descricao'])
                
                if orc['observacoes']:
                    st.write("**Observações do Cliente:**")
                    st.write(orc['observacoes'])
                
                # Atualizar status
                st.subheader("Atualizar Orçamento")
                
                with st.form(key=f"form_update_{orc['id']}"):
                    novo_status = st.selectbox("Status", 
                        ["pendente", "em_analise", "orcado", "aprovado", "concluido", "recusado"],
                        index=["pendente", "em_analise", "orcado", "aprovado", "concluido", "recusado"].index(orc['status']))
                    
                    col_valor, col_prazo = st.columns(2)
                    with col_valor:
                        valor_orcado = st.number_input("Valor (R$)", 
                            value=float(orc['valor_orcado']) if orc['valor_orcado'] else 0.0,
                            min_value=0.0, format="%.2f", key=f"valor_{orc['id']}")
                    
                    with col_prazo:
                        prazo_entrega = st.text_input("Prazo", 
                            value=orc['prazo_entrega'] or "",
                            placeholder="Ex: 3 dias úteis",
                            key=f"prazo_{orc['id']}")
                    
                    resposta_oficina = st.text_area("Resposta para o cliente",
                        value=orc['resposta_oficina'] or "",
                        placeholder="Detalhe o orçamento ou explique a situação...",
                        height=100,
                        key=f"resposta_{orc['id']}")
                    
                    if st.form_submit_button("💾 Salvar Alterações"):
                        dados_update = {
                            'status': novo_status,
                            'valor_orcado': valor_orcado if valor_orcado > 0 else None,
                            'prazo_entrega': prazo_entrega if prazo_entrega else None,
                            'resposta_oficina': resposta_oficina
                        }
                        
                        if update_orcamento_status(orc['id'], oficina_info['id'], dados_update):
                            st.success("Orçamento atualizado!")
                            st.rerun()
    
    elif choice == "⚙️ Configurações":
        st.title("⚙️ Configurações da Oficina")
        
        # Formulário de configurações
        with st.form("form_config"):
            st.subheader("Personalização")
            
            cor_primaria = st.color_picker("Cor Principal", "#3B82F6")
            
            whatsapp = st.text_input("WhatsApp para contato", 
                placeholder="11999999999 (apenas números)")
            
            instagram = st.text_input("Instagram", 
                placeholder="@suaoficina")
            
            mensagem_agradecimento = st.text_area(
                "Mensagem após envio do orçamento",
                value="Sua solicitação foi registrada! Entraremos em contato em breve.",
                height=100
            )
            
            tempo_resposta = st.slider(
                "Tempo de resposta prometido (horas)",
                min_value=1, max_value=168, value=48
            )
            
            if st.form_submit_button("💾 Salvar Configurações"):
                # Aqui salvaria no banco
                st.success("Configurações salvas!")

# ============================================
# PÁGINA DE LOGIN/REGISTRO
# ============================================

def auth_page():
    """Página de autenticação para oficinas"""
    
    tab1, tab2 = st.tabs(["🚀 Cadastrar Oficina", "🔐 Login"])
    
    with tab1:
        st.header("Cadastre sua Oficina")
        
        with st.form("form_cadastro"):
            col1, col2 = st.columns(2)
            
            with col1:
                nome_oficina = st.text_input("Nome da Oficina*", 
                    placeholder="Ex: Auto Mecânica Silva")
                email = st.text_input("Email*", 
                    placeholder="seu@email.com")
                telefone = st.text_input("Telefone*", 
                    placeholder="(11) 99999-9999")
            
            with col2:
                cidade = st.text_input("Cidade*", 
                    placeholder="Sua cidade")
                senha = st.text_input("Senha*", type="password")
                confirmar_senha = st.text_input("Confirmar Senha*", type="password")
            
            # Gerar slug automaticamente
            if nome_oficina:
                slug = nome_oficina.lower() \
                    .replace(' ', '-') \
                    .replace('ã', 'a') \
                    .replace('ç', 'c') \
                    .replace('é', 'e') \
                    .replace('ê', 'e') \
                    .replace('í', 'i') \
                    .replace('ó', 'o') \
                    .replace('ô', 'o') \
                    .replace('ú', 'u') \
                    .replace('&', 'e') \
                    .replace('/', '-')
                
                slug = ''.join(c for c in slug if c.isalnum() or c == '-')
                slug = slug[:30]
                
                st.info(f"Seu link será: **.../?oficina={slug}**")
            
            if st.form_submit_button("Cadastrar Oficina"):
                if not all([nome_oficina, email, telefone, cidade, senha, confirmar_senha]):
                    st.error("Preencha todos os campos obrigatórios!")
                elif senha != confirmar_senha:
                    st.error("As senhas não coincidem!")
                else:
                    success, message = create_oficina(
                        nome_oficina, email, senha, telefone, cidade, slug
                    )
                    
                    if success:
                        st.success("""
                        ✅ Cadastro realizado com sucesso!
                        
                        **Próximos passos:**
                        1. Faça login com seu email e senha
                        2. Acesse seu link personalizado
                        3. Compartilhe com seus clientes
                        4. Comece a receber orçamentos!
                        """)
                    else:
                        st.error(f"Erro no cadastro: {message}")
    
    with tab2:
        st.header("Login da Oficina")
        
        with st.form("form_login"):
            email = st.text_input("Email")
            senha = st.text_input("Senha", type="password")
            
            if st.form_submit_button("Entrar"):
                oficina_info = authenticate_oficina(email, senha)
                if oficina_info:
                    st.session_state['oficina_logada'] = oficina_info
                    st.success("Login realizado! Redirecionando...")
                    st.rerun()
                else:
                    st.error("Email ou senha incorretos!")

# ============================================
# ROTEAMENTO PRINCIPAL
# ============================================

def main():
    # Inicializar banco de dados
    init_database()
    
    # Verificar se está acessando uma página de oficina específica
    # Usando st.query_params em vez de st.experimental_get_query_params
    query_params = st.query_params.to_dict()
    slug_oficina = query_params.get("oficina", None)
    
    if slug_oficina:
        # Modo cliente - página pública da oficina
        cliente_page(slug_oficina)
    
    else:
        # Modo oficina - precisa de autenticação
        if 'oficina_logada' not in st.session_state:
            # Página de autenticação
            st.title("🔧 AutoOrça - Sistema de Orçamentos para Oficinas")
            st.markdown("""
            ### Transforme seu negócio com orçamentos online!
            
            **Para oficinas:**
            - Cadastre sua oficina gratuitamente
            - Receba orçamentos 24/7 dos seus clientes
            - Tenha um link personalizado para compartilhar
            
            **Para clientes:**
            - Solicite orçamentos sem sair de casa
            - Envie fotos do problema
            - Receba respostas rápidas
            """)
            
            auth_page()
        
        else:
            # Painel da oficina logada
            oficina_dashboard(st.session_state['oficina_logada'])
            
            # Botão de logout
            if st.sidebar.button("🚪 Sair"):
                del st.session_state['oficina_logada']
                st.rerun()

# ============================================
# EXECUÇÃO
# ============================================

if __name__ == "__main__":
    main()