import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from datetime import datetime
import json

st.set_page_config(
    page_title='PolyEdge — Whale Tracker',
    page_icon='🐋',
    layout='wide',
    initial_sidebar_state='expanded',
)

st.markdown('''<style>
.stApp { background-color: #0a0a0f; color: #e8e8f0; }
section[data-testid="stSidebar"] { background-color: #12121a; border-right: 1px solid #2a2a3d; }
.stMetric { background: #12121a; border: 1px solid #2a2a3d; border-radius: 12px; padding: 16px; }
.stMetricLabel { color: #8888a8 !important; font-family: monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; }
.stMetricValue { color: #e8e8f0 !important; font-family: monospace; font-size: 24px; font-weight: bold; }
.stDataFrame { background: #12121a; }
div[data-testid="stMetricDelta"] svg { display: none; }
h1, h2, h3 { color: #e8e8f0 !important; font-family: monospace !important; }
.stSelectbox label, .stTextInput label { color: #8888a8 !important; font-family: monospace !important; }
.stTabs [data-baseweb="tab"] { font-family: monospace; color: #8888a8; }
.stTabs [aria-selected="true"] { color: #00d4aa !important; }
footer { display: none; }
#MainMenu { display: none; }
</style>''', unsafe_allow_html=True)
GAMMA_API = 'https://gamma-api.polymarket.com'
DATA_API = 'https://data-api.polymarket.com'

@st.cache_data(ttl=60)
def fetch_markets(limit=100):
    try:
        r = requests.get(f'{GAMMA_API}/markets', params={'limit': limit, 'active': True, 'closed': False}, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f'API error: {e}')
        return []

@st.cache_data(ttl=60)
def fetch_market_trades(condition_id, limit=50):
    try:
        r = requests.get(f'{DATA_API}/trades', params={'conditionId': condition_id, 'limit': limit}, timeout=10)
        r.raise_for_status()
        return r.json()
    except:
        return []

@st.cache_data(ttl=120)
def fetch_wallet_positions(address):
    try:
        r = requests.get(f'{DATA_API}/positions', params={'user': address, 'sizeThreshold': 0.01}, timeout=10)
        r.raise_for_status()
        return r.json()
    except:
        return []
with st.sidebar:
    st.markdown('## 🐋 `PolyEdge`')
    st.caption('WHALE INTELLIGENCE')
    st.divider()
    wallet = st.text_input('Wallet Address', value='0x4bbe10ba5b7f6df147c0dae17b46', help='Enter a Polymarket wallet address')
    st.divider()
    page = st.radio('Navigate', ['🏠 Dashboard', '🐋 Whale Profile', '📊 Markets', '🔴 Live Feed'], label_visibility='collapsed')
    st.divider()
    if st.button('🔄 Refresh Data'):
        st.cache_data.clear()
    st.caption('Data: Polymarket CLOB API\\n+ Gamma Markets API\\n+ data-api.polymarket.com')
    st.caption('Updates every 60s')
markets = fetch_markets()

def parse_markets(raw):
    rows = []
    for m in raw:
        try:
            question = m.get('question', 'N/A')
            volume = float(m.get('volume', 0) or 0)
            liquidity = float(m.get('liquidity', 0) or 0)
            category = m.get('category', 'other')
            prices = m.get('outcomePrices', [])
            if isinstance(prices, str):
                prices = json.loads(prices)
            yes_pct = round(float(prices[0]) * 100, 1) if prices else 0
            no_pct = round(float(prices[1]) * 100, 1) if len(prices) > 1 else round(100 - yes_pct, 1)
            rows.append({
                'Market': question,
                'YES %': yes_pct,
                'NO %': no_pct,
                'Volume': volume,
                'Liquidity': liquidity,
                'Category': category,
                'id': m.get('id', ''),
                'conditionId': m.get('conditionId', ''),
            })
        except:
            continue
    return pd.DataFrame(rows)

df = parse_markets(markets)
if page == '🏠 Dashboard':
    st.markdown('# 🏠 `Market Dashboard`')
    st.caption('Live Polymarket data — top markets by volume')
    c1, c2, c3, c4 = st.columns(4)
    c1.metric('Active Markets', len(df))
    c2.metric("Total Volume", f"${df['Volume'].sum()/1e6:.2f}M")
    c3.metric("Total Liquidity", f"${df['Liquidity'].sum()/1e6:.2f}M")
    c4.metric('Last Updated', datetime.now().strftime('%H:%M:%S'))
    cats = ['All'] + sorted(df['Category'].dropna().unique().tolist()) if not df.empty else ['All']
    selected_cat = st.selectbox('Filter by category', cats)
    filtered = df if selected_cat == 'All' else df[df['Category'] == selected_cat]
    st.dataframe(
        filtered[['Market', 'YES %', 'NO %', 'Volume']].sort_values('Volume', ascending=False).reset_index(drop=True),
        use_container_width=True, hide_index=True,
        column_config={"Volume": st.column_config.NumberColumn(format="$%.0f")}
    )
    st.markdown('#### 📦 Volume Heatmap (Top 20)')
    top20 = filtered.nlargest(20, 'Volume') if not filtered.empty else filtered
    if not top20.empty:
        fig = px.bar(top20, x='Market', y='YES %', color='YES %',
                     color_continuous_scale=['#ef4444', '#f59e0b', '#10b981'],
                     range_color=[0, 100])
        fig.update_layout(
            plot_bgcolor='#0a0a0f', paper_bgcolor='#0a0a0f',
            font=dict(color='#8888a8', family='monospace'),
            xaxis=dict(tickangle=45), height=450, showlegend=False
        )
        st.plotly_chart(fig, use_container_width=True)
elif page == '🐋 Whale Profile':
    st.markdown('# 🐋 `Whale Profile`')
    st.caption(f'Tracking wallet: {wallet}')
    positions = fetch_wallet_positions(wallet)
    if positions:
        pos_df = pd.DataFrame(positions)
        st.metric('Open Positions', len(pos_df))
        st.dataframe(pos_df, use_container_width=True)
    else:
        st.info('No positions found for this wallet, or API is unavailable.')
        st.markdown('#### 🔍 Example Whale Wallets')
        st.code('0x1234...abcd — Top trader by volume')

elif page == '📊 Markets':
    st.markdown('# 📊 `Market Explorer`')
    st.caption('Browse and search all active markets')
    search = st.text_input('🔍 Search markets', placeholder='Type to search...')
    show_df = df[df['Market'].str.contains(search, case=False, na=False)] if search else df
    st.dataframe(
        show_df[['Market', 'YES %', 'NO %', 'Volume', 'Liquidity', 'Category']].sort_values('Volume', ascending=False).reset_index(drop=True),
        use_container_width=True, hide_index=True,
        column_config={
            "Volume": st.column_config.NumberColumn(format="$%.0f"),
            "Liquidity": st.column_config.NumberColumn(format="$%.0f"),
        }
    )
    if not show_df.empty:
        fig2 = px.scatter(show_df, x='Volume', y='Liquidity', hover_data=['Market'],
                          color='YES %', size='Volume',
                          color_continuous_scale=['#ef4444', '#10b981'])
        fig2.update_layout(
            plot_bgcolor='#0a0a0f', paper_bgcolor='#0a0a0f',
            font=dict(color='#8888a8', family='monospace'), height=500
        )
        st.plotly_chart(fig2, use_container_width=True)

elif page == '🔴 Live Feed':
    st.markdown('# 🔴 `Live Feed`')
    st.caption('Recent large trades across Polymarket')
    if not df.empty:
        sample_market = df.iloc[0]
        cid = sample_market.get('conditionId', '')
        if cid:
            trades = fetch_market_trades(cid)
            if trades:
                tdf = pd.DataFrame(trades)
                st.dataframe(tdf.head(20), use_container_width=True)
            else:
                st.info('No recent trades available.')
        else:
            st.info('Select a market to view trades.')
    else:
        st.warning('No market data available.')
