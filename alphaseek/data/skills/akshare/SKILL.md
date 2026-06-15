---
name: akshare
version: 1.0.0
description: "PRIMARY SOURCE for all numerical market data. Access China, US, and global financial data via AkShare: stock prices, market caps, trading volumes, macro indicators (GDP, CPI, PMI, rates), financial statements, and real-time quotes. Use this skill for ANY numerical/quantitative market data needs."
author: Alphaseek Team
license: MIT
tags: [finance, macro, china, us, global, stocks, data, akshare, market-data, numerical]
dependencies: [akshare, pandas]
compatibility:
  alphaseek: ">=0.1.0"
---

# AkShare Financial Data Skill

**Type:** Python Script Skill  
**Purpose:** PRIMARY source for all numerical market data - stock prices, financial metrics, macro indicators, and real-time quotes

## Overview

**USE THIS SKILL FOR ALL NUMERICAL MARKET DATA.** AkShare is your go-to tool for quantitative financial information:

- **Stock Market Data:** Real-time prices, historical quotes, market caps, trading volumes, P/E ratios
- **China Macro:** GDP, CPI, PPI, PMI, LPR, Shibor, unemployment, money supply (M2)
- **US Macro:** GDP, CPI, PPI, Non-farm payrolls, unemployment, Fed rates, ISM PMI
- **Global Macro:** Eurozone, Japan, UK, and other major economies
- **Financial Statements:** Balance sheets, income statements, cash flow statements
- **Industry Data:** Sector performance, industry classifications, concept stocks

## Prerequisites

AkShare must be installed in the Python environment:

```bash
pip install akshare
```

## How to Use This Skill

Use the `run_script` function to execute AkShare Python code. The script will return data as JSON or formatted text.

## API Reference

### China Macro Economics (中国宏观)

#### GDP Data

```python
import akshare as ak

# 中国GDP年率报告 (China GDP YoY)
df = ak.macro_china_gdp_yearly()
# Returns: 商品, 日期, 今值, 预测值, 前值

# 中国GDP季度数据 (China GDP Quarterly)
df = ak.macro_china_gdp()
# Returns: 季度, 国内生产总值-绝对值, 国内生产总值-同比增长, 第一/二/三产业数据
```

#### CPI/PPI Data

```python
import akshare as ak

# 中国CPI年率 (China CPI YoY)
df = ak.macro_china_cpi_yearly()

# 中国CPI月率 (China CPI MoM)
df = ak.macro_china_cpi_monthly()

# 中国PPI年率 (China PPI YoY)
df = ak.macro_china_ppi_yearly()
```

#### PMI Data

```python
import akshare as ak

# 中国官方制造业PMI
df = ak.macro_china_pmi_yearly()

# 中国财新制造业PMI
df = ak.macro_china_cx_pmi_yearly()

# 中国财新服务业PMI
df = ak.macro_china_cx_services_pmi_yearly()

# 中国非制造业PMI
df = ak.macro_china_non_man_pmi()
```

#### Interest Rates

```python
import akshare as ak

# 中国央行利率决议
df = ak.macro_china_bank_rate()

# LPR利率
df = ak.macro_china_lpr()

# 存款准备金率
df = ak.macro_china_reserve_requirement_ratio()

# Shibor利率
df = ak.rate_interbank(market="中国", symbol="Shibor人民币", indicator="隔夜")
```

#### Employment

```python
import akshare as ak

# 城镇调查失业率
df = ak.macro_china_urban_unemployment()
```

#### Money Supply

```python
import akshare as ak

# M2货币供应
df = ak.macro_china_money_supply()

# 社会融资规模
df = ak.macro_china_society_financing()
```

### US Macro Economics (美国宏观)

```python
import akshare as ak

# 美国GDP
df = ak.macro_usa_gdp_monthly()

# 美国CPI
df = ak.macro_usa_cpi_monthly()

# 美国PPI
df = ak.macro_usa_ppi()

# 美国非农就业
df = ak.macro_usa_nfp_monthly()

# 美国失业率
df = ak.macro_usa_unemployment_rate()

# 美联储利率决议
df = ak.macro_usa_interest_rate()

# 美国PMI
df = ak.macro_usa_ism_pmi()
```

### Global Macro Economics

```python
import akshare as ak

# 欧元区GDP
df = ak.macro_euro_gdp_yoy()

# 欧元区CPI
df = ak.macro_euro_cpi_yoy()

# 日本GDP
df = ak.macro_japan_gdp_yearly()
```

### Stock Market Data (A股数据)

#### Real-time Quotes

```python
import akshare as ak

# A股实时行情 (东方财富)
df = ak.stock_zh_a_spot_em()
# Returns: 代码, 名称, 最新价, 涨跌幅, 涨跌额, 成交量, 成交额, 振幅, 最高, 最低, 今开, 昨收, 量比, 换手率, 市盈率, 市净率

# 单只股票实时行情
df = ak.stock_individual_info_em(symbol="000001")
```

#### Historical Data

```python
import akshare as ak

# A股历史数据 (日线)
df = ak.stock_zh_a_hist(symbol="000001", period="daily", start_date="20240101", end_date="20241231", adjust="qfq")
# period: daily, weekly, monthly
# adjust: "", qfq (前复权), hfq (后复权)

# 分钟数据
df = ak.stock_zh_a_hist_min_em(symbol="000001", period="1", adjust="")
# period: 1, 5, 15, 30, 60 (分钟)
```

#### Financial Statements

```python
import akshare as ak

# 资产负债表
df = ak.stock_balance_sheet_by_report_em(symbol="SH600519")

# 利润表
df = ak.stock_profit_sheet_by_report_em(symbol="SH600519")

# 现金流量表
df = ak.stock_cash_flow_sheet_by_report_em(symbol="SH600519")

# 主要财务指标
df = ak.stock_financial_analysis_indicator(symbol="SH600519")
```

#### Stock Info

```python
import akshare as ak

# A股代码名称表
df = ak.stock_info_a_code_name()

# 个股信息
df = ak.stock_individual_info_em(symbol="000001")
```

### Industry/Sector Data

```python
import akshare as ak

# 申万行业分类
df = ak.sw_index_daily_indicator(symbol="801010")  # 农林牧渔

# 行业板块行情 (东方财富)
df = ak.stock_board_industry_name_em()

# 行业板块成分股
df = ak.stock_board_industry_cons_em(symbol="半导体")

# 概念板块行情
df = ak.stock_board_concept_name_em()

# 概念板块成分股
df = ak.stock_board_concept_cons_em(symbol="人工智能")
```

### Fund Flows (资金流向)

```python
import akshare as ak

# 北向资金
df = ak.stock_hsgt_north_net_flow_in_em(symbol="北向")

# 行业资金流向
df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="行业资金流")

# 个股资金流向
df = ak.stock_individual_fund_flow(stock="000001", market="sz")
```

## Usage Examples

### Example 1: Get Latest China GDP

```python
import akshare as ak
import json

df = ak.macro_china_gdp_yearly()
# Get latest 5 records
latest = df.tail(5).to_dict(orient='records')
print(json.dumps(latest, ensure_ascii=False, indent=2))
```

### Example 2: Compare China vs US PMI

```python
import akshare as ak

# China PMI
china_pmi = ak.macro_china_pmi_yearly()
china_latest = china_pmi.tail(3)

# US PMI
us_pmi = ak.macro_usa_ism_pmi()
us_latest = us_pmi.tail(3)

print("China PMI (latest 3):")
print(china_latest)
print("\nUS PMI (latest 3):")
print(us_latest)
```

### Example 3: Get AI Industry Stocks

```python
import akshare as ak

# Get AI concept stocks
df = ak.stock_board_concept_cons_em(symbol="人工智能")
print(f"AI概念股数量: {len(df)}")
print(df[['代码', '名称', '最新价', '涨跌幅']].head(20))
```

### Example 4: Get A股 Macro-linked Data

```python
import akshare as ak

# 北向资金流入 (reflects foreign sentiment)
north_flow = ak.stock_hsgt_north_net_flow_in_em(symbol="北向")
print("北向资金净流入 (近5日):")
print(north_flow.tail(5))
```

## Error Handling

AkShare may fail due to:
- Network issues
- API rate limits
- Data source unavailability

Always wrap calls in try/except:

```python
import akshare as ak

try:
    df = ak.macro_china_gdp_yearly()
    if df.empty:
        print("No data returned")
    else:
        print(df.tail(5))
except Exception as e:
    print(f"Error fetching data: {e}")
```

## Data Freshness

- Macro data: Updated when official releases occur (monthly/quarterly)
- Stock quotes: Real-time during trading hours
- Historical data: Daily updates

## Reference

- **AkShare Documentation:** https://akshare.akfamily.xyz/
- **AkShare GitHub:** https://github.com/akfamily/akshare
- **Macro Data:** https://akshare.akfamily.xyz/data/macro/macro.html

## Version History

### 1.0.0 (2026-06-12)
- Initial release with China/US macro economics functions
- Stock market data functions
- Industry/sector data functions
