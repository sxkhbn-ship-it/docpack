# Measured Token Savings (real run)

**Command:** `C:\dev\docpack\.venv\Scripts\python.exe -m docpack convert C:\dev\docpack\assets\sample_dirty.pdf --json`

| Metric | Value |
| :--- | ---: |
| Raw tokens | 1213 |
| Clean tokens | 775 |
| Tokens saved | 438 |
| Reduction | **36.11%** |
| Pages | 6 |

## Cleaned Markdown

```markdown
Q3 2024 Business Review / 第三季度业务回顾
This quarter the sales team achieved outstanding growth across the Asia-Pacific region,
driven by the new enterprise packaging pipeline and improved retention metrics.
本季度销售团队在亚太地区取得了突破性增长，主要得益于新的企业级包装产品线以及客户留存率的显著提升。
Key highlights include a 27% increase in ARR and a reduction of support ticket volume by 18% after deploying the offline document cleaner to partner operations.

Regional Performance / 区域业绩
North America remained the largest contributor while Greater China delivered the fastest relative expansion this fiscal period.
北美继续贡献最大份额，大中华区实现了最快的相对扩张。合作伙伴启用包已本地化为简体中文与日语版本。
Operational notes: partner enablement kits were localized into zh-CN and ja-JP, reducing onboarding time for new distributors.

Shipment & Revenue Table / 出货与营收表
The following table summarizes unit shipments and revenue by region for Q3.
下表汇总了第三季度各区域的出货量与营收数据，供董事会审阅。
Region / 区域 Units Revenue (USD) YoY
North America 12,480 4,320,000 +14%
Greater China 9,210 2,870,000 +31%
EMEA 7,640 2,150,000 +9%
APAC (ex-CN) 5,330 1,480,000 +22%
LATAM 2,105 610,000 +6%

Risks & Mitigations / 风险与应对
Supply-chain volatility remains the primary risk. We diversified vendors for metal fabrication and introduced dual-source logistics contracts in Shanghai and Rotterdam.
供应链波动仍是主要风险。我们已对金属加工环节实施多供应商策略，并在上海与鹿特丹签署了双源物流合同。
Secondary risks include FX exposure on USDdenominated contracts and delayed certification for the EU market.

Partner Enablement / 伙伴赋能
Offline AI document pipelines remain the preferred path for partners who cannot upload sensitive files to public cloud services.
对于无法将敏感文件上传公有云的合作伙伴，离线 AI 文档流水线仍然是首选路径，本季度启用率提升了二十一个百分点。
Playbooks were shipped in Markdown so that field engineers can pack them with docpack before every customer workshop.

Outlook / 展望
Looking ahead, management expects continued double-digit growth if the offline packaging workflow stays the default for regulated industries.
展望未来，若离线打包工作流继续成为受监管行业的默认路径，管理层预计将保持两位数增长，并在下一财年扩大 CLI 与 MCP 覆盖面。
Action items: finalize Q4 SKU pricing, ship partner playbooks, and publish the opensource CLI release notes before the board review.
```

## Raw Extracted Text (before cleaning)

```text
ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Q3 2024 Business Review / 第三季度业务回顾
This quarter the sales team achieved out-
standing growth across the Asia-Pacific region,
driven by the new enterprise packaging
pipeline and improved retention metrics.
本季度销售团队在亚太地区取得了突
破性增长，主要得益于新的企业级包装产
品线以及客户留存率的显著提升。
Key highlights include a 27% increase in ARR
and a reduction of support ticket volume by
18% after deploying the offline document
cleaner to partner operations.
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 1 —
Page 1 of 6

----- PAGE BREAK -----

ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Regional Performance / 区域业绩
North America remained the largest contribu-
tor while Greater China delivered the fastest
relative expansion this fiscal period.
北美继续贡献最大份额，大中华区实现了最
快的相对扩张。合作伙伴启用包已本地化为
简体中文与日语版本。
Operational notes: partner enablement kits
were localized into zh-CN and ja-JP, reduc-
ing onboarding time for new distributors.
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 2 —
Page 2 of 6

----- PAGE BREAK -----

ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Shipment & Revenue Table / 出货与营收表
The following table summarizes unit ship-
ments and revenue by region for Q3.
下表汇总了第三季度各区域的出货量与
营收数据，供董事会审阅。
Region / 区域 Units Revenue (USD) YoY
North America 12,480 4,320,000 +14%
Greater China 9,210 2,870,000 +31%
EMEA 7,640 2,150,000 +9%
APAC (ex-CN) 5,330 1,480,000 +22%
LATAM 2,105 610,000 +6%
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 3 —
Page 3 of 6

----- PAGE BREAK -----

ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Risks & Mitigations / 风险与应对
Supply-chain volatility remains the primary
risk. We diversified vendors for metal fab-
rication and introduced dual-source logistics
contracts in Shanghai and Rotterdam.
供应链波动仍是主要风险。我们已对金属加工
环节实施多供应商策略，并在上海与鹿特丹签
署了双源物流合同。
Secondary risks include FX exposure on USD-
denominated contracts and delayed certifi-
cation for the EU market.
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 4 —
Page 4 of 6

----- PAGE BREAK -----

ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Partner Enablement / 伙伴赋能
Offline AI document pipelines remain the pre-
ferred path for partners who cannot upload
sensitive files to public cloud services.
对于无法将敏感文件上传公有云的合作伙伴，
离线 AI 文档流水线仍然是首选路径，本季度
启用率提升了二十一个百分点。
Playbooks were shipped in Markdown so that
field engineers can pack them with docpack
before every customer workshop.
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 5 —
Page 5 of 6

----- PAGE BREAK -----

ACME Corp Confidential · Quarterly Report 2024 INTERNAL USE ONLY
Do not distribute outside ACME · Document ID: ACME-Q3-2024-REV3
Outlook / 展望
Looking ahead, management expects contin-
ued double-digit growth if the offline packag-
ing workflow stays the default for regulated
industries.
展望未来，若离线打包工作流继续成为受监管
行业的默认路径，管理层预计将保持两位数增
长，并在下一财年扩大 CLI 与 MCP 覆盖面。
Action items: finalize Q4 SKU pricing, ship
partner playbooks, and publish the open-
source CLI release notes before the board
review.
ACME Corp · Confidential · Printed for board package https://intranet.acme.example/q3
— 6 —
Page 6 of 6
```
