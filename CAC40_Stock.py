import streamlit as st
import pandas as pd
import sqlite3
import logging
import seaborn as sns
import matplotlib.pyplot as plt
import os


st.set_page_config(page_title="RevStock - CAC40 Stock Analysis", layout="wide")

st.markdown("""
    <div style='text-align: center; margin-top: 30px;'>
        <h1 style='font-size: 60px; margin-bottom: 0;'>📈 RevStock 📈</h1>
        <h2 style='font-weight: normal; margin-top: 5px;'>Stock Analysis Dashboard</h2>
        <h1 style='font-size: 40px; margin-top: 10px;'>📊 CAC40 Stock Analysis 📊</h1>
    </div>
    <hr style='border: 1px solid #bbb; margin-top: 30px;'/>
""", unsafe_allow_html=True)

# ========== Setup ==========
os.makedirs("outputs", exist_ok=True)
logging.basicConfig(
    filename='revstock.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# ========== Exceptions ==========
class DataLoadError(Exception): pass
class QueryExecutionError(Exception): pass

# ========== Load Data ==========
def load_data():
    try:
        stocks_df = pd.read_csv("CAC40_100_per_company.csv")  # Local file
        sectors_df = pd.read_csv("sectors_companies.csv")

        # Rename for consistency
        stocks_df = stocks_df.rename(columns={
            'Companies': 'company', 'Date': 'date', 'Open': 'open',
            'Closing_Price': 'close', 'Daily_High': 'high', 'Daily_Low': 'low',
            'Volume': 'volume'
        })

        # Clean volume column
        stocks_df['volume'] = stocks_df['volume'].astype(str).str.replace(',', '').astype(float)

        # Save to SQLite
        conn = sqlite3.connect("stock_data.db")
        stocks_df.to_sql("stocks", conn, if_exists="replace", index=False)
        return conn, stocks_df, sectors_df

    except Exception as e:
        logging.error(f"Data Load Error: {e}")
        st.error(f"❌ Failed to load data: {e}")  # 👈 This shows the error
        raise DataLoadError

# ========== Plot Helper ==========
def save_plot(df, name, x, y, kind='bar', hue=None):
    plt.figure(figsize=(10, 6))
    if kind == 'line':
        sns.lineplot(data=df, x=x, y=y, hue=hue)
    elif kind == 'bar':
        sns.barplot(data=df, x=x, y=y, hue=hue)
    elif kind == 'hist':
        sns.histplot(data=df[y], bins=20)
    plt.xticks(rotation=45)
    plt.tight_layout()
    plot_path = f"outputs/{name}.png"
    plt.savefig(plot_path)
    st.image(plot_path)
    plt.close()

# ========== Functionalities ==========
def show_info(stocks_df):
    st.write("### Dataset Information")
    buffer = pd.DataFrame(stocks_df.dtypes).T
    buffer.columns = stocks_df.columns
    st.dataframe(buffer)

def avg_closing_price(conn):
    query = "SELECT company, AVG(close) as avg_close FROM stocks GROUP BY company"
    df = pd.read_sql_query(query, conn)
    st.dataframe(df)
    save_plot(df, "avg_close", x="company", y="avg_close")

def losses_on_day(conn):
    query = "SELECT date, company, open, close FROM stocks WHERE close < open"
    df = pd.read_sql_query(query, conn)
    df['loss'] = df['open'] - df['close']
    st.dataframe(df)
    save_plot(df, "daily_losses", x="company", y="loss")

def display_sectors(sectors_df):
    expanded = sectors_df.set_index('Sector')['Companies'].str.split(', ').explode().reset_index()
    expanded.columns = ['Sector', 'Company']
    st.dataframe(expanded)

def daily_price_change(conn):
    query = "SELECT date, company, high, low, (high - low) AS change FROM stocks"
    df = pd.read_sql_query(query, conn)
    st.dataframe(df)
    save_plot(df, "price_change", x="date", y="change", kind="line", hue="company")

def largest_gains_losses(conn):
    query = "SELECT date, company, (close - open) as gain_loss FROM stocks ORDER BY ABS(close - open) DESC LIMIT 10"
    df = pd.read_sql_query(query, conn)
    st.dataframe(df)
    save_plot(df, "largest_gain_loss", x="company", y="gain_loss")

def volume_on_gain_loss_days(conn):
    query = "SELECT date, company, volume, (close - open) as gain_loss FROM stocks ORDER BY ABS(close - open) DESC LIMIT 10"
    df = pd.read_sql_query(query, conn)
    st.dataframe(df[['date', 'company', 'volume']])
    save_plot(df, "volume_gain_loss", x="date", y="volume", kind='line', hue="company")

def compare_metrics(conn, company1, company2):
    query = f"""
    SELECT company,
           ROUND(AVG(close), 2) AS avg_close,
           ROUND(SQRT(AVG(close * close) - AVG(close) * AVG(close)), 2) AS volatility,
           ROUND((MAX(close)-MIN(close))/MIN(close), 2) AS total_return
    FROM stocks
    WHERE company IN ('{company1}', '{company2}')
    GROUP BY company
    """
    df = pd.read_sql_query(query, conn)

    # Show table
    st.write("### Company Metrics Comparison")
    st.dataframe(df)

    # Save CSV
    csv_path = "outputs/orange_vs_vivendi_metrics.csv"
    df.to_csv(csv_path, index=False)
    st.download_button("📥 Download Metrics CSV", data=df.to_csv(index=False), file_name="orange_vs_vivendi_metrics.csv", mime="text/csv")

    # Recommendation
    best = df.sort_values("total_return", ascending=False).iloc[0]
    st.success(f"✅ Based on total return, **{best['company']}** is better to buy.")

def compare_cap_atos(conn):
    st.write("## Company Metrics Comparison: Capgemini vs Atos")

    # 1. Calculate metrics
    query = """
    SELECT company,
           ROUND(AVG(close), 2) AS avg_close,
           ROUND(SQRT(AVG(close * close) - AVG(close) * AVG(close)), 2) AS volatility,
           ROUND((MAX(close)-MIN(close))/MIN(close), 2) AS total_return
    FROM stocks
    WHERE company IN ('Capgemini', 'Atos')
    GROUP BY company
    """
    df = pd.read_sql_query(query, conn)

    # 2. Display metrics table
    st.dataframe(df)

    # 3. CSV download
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Download Metrics CSV",
        data=csv,
        file_name="capgemini_vs_atos_metrics.csv",
        mime='text/csv'
    )

    # 4. Recommendation
    best = df.sort_values("total_return", ascending=False).iloc[0]
    st.success(f"✅ Based on total return, **{best['company']}** is better to buy.")

    # 5. Price trend line chart
    st.write("### 📈 Closing Price Trend (Line Chart)")
    line_query = """
    SELECT date, company, close FROM stocks
    WHERE company IN ('Capgemini', 'Atos')
    ORDER BY date
    """
    prices_df = pd.read_sql_query(line_query, conn)

    fig, ax = plt.subplots(figsize=(10, 4))
    for company in ['Capgemini', 'Atos']:
        subset = prices_df[prices_df['company'] == company]
        ax.plot(subset['date'], subset['close'], label=company)

    ax.set_xlabel("Date")
    ax.set_ylabel("Closing Price")
    ax.set_title("Capgemini vs Atos - Closing Price Trend")
    ax.legend()
    ax.grid(True)

    st.pyplot(fig)


def profit_or_loss(conn):
    query = "SELECT *, close > open AS profit FROM stocks"
    df = pd.read_sql_query(query, conn)
    st.dataframe(df[['date', 'company', 'open', 'close', 'profit']])

# ========== Streamlit UI ==========
def main():
    st.title("📊 CAC40 Stock Analysis")

    try:
        conn, stocks_df, sectors_df = load_data()

        options = {
            "1. Show Database Info": lambda: show_info(stocks_df),
            "2. Average Closing Price": lambda: avg_closing_price(conn),
            "3. Losses on the Day": lambda: losses_on_day(conn),
            "4. Display Company Sectors": lambda: display_sectors(sectors_df),
            "5. Daily Price Change": lambda: daily_price_change(conn),
            "6. Largest Gains or Losses": lambda: largest_gains_losses(conn),
            "7. Volume on Big Gain/Loss Days": lambda: volume_on_gain_loss_days(conn),
            "8. Compare Orange vs Vivendi Metrics": lambda: compare_metrics(conn, "Orange", "Vivendi"),
            "9. Compare Capgemini vs Atos": lambda: compare_cap_atos(conn),
            "10. Profit or Loss Check": lambda: profit_or_loss(conn)
        }

        choice = st.sidebar.selectbox("Select Functionality", list(options.keys()))
        options[choice]()

    except DataLoadError:
        st.error("❌ Failed to load data.")
    except Exception as e:
        st.error(f"❌ Unexpected Error: {e}")



if __name__ == "__main__":
    main()