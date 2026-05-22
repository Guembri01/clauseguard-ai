#!/bin/bash
# ClauseGuard AI — Complete API Test Suite
set -o pipefail

BASE="http://localhost:8001/api/v1"
pass=0; fail=0

chk() {
  local name="$1" exp="$2" act="$3"
  if [ "$act" = "$exp" ]; then
    echo "  [PASS] $name"; pass=$((pass+1))
  else
    echo "  [FAIL] $name (expected $exp, got $act)"; fail=$((fail+1))
  fi
}
CT="Content-Type: application/json"

echo "=========================================="
echo "  ClauseGuard AI — Full Endpoint Tests"
echo "=========================================="
echo ""

# ---- Setup: fresh test credentials (no MFA) ----
TEST_EMAIL="testrunner_$(date +%s)@clauseguard-test.com"
TEST_PW="RunnerPass123!"
MFA_SECRET="5XXJ4PMSWWGLYWC2QCEHV5BTX7JJUIUJ"
TOTP=$(python -c "import pyotp; print(pyotp.TOTP('${MFA_SECRET}').now())")

# Admin token (MFA-enabled, for seeded data)
ADMIN_TOKEN=$(curl -s -c /tmp/cgadmin_cookies.txt -X POST ${BASE}/auth/login \
  -H "${CT}" -d "{\"email\":\"admin@acme-legal.com\",\"password\":\"SecurePass123!\",\"mfa_code\":\"${TOTP}\"}" \
  | python -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))")
AH="Authorization: Bearer ${ADMIN_TOKEN}"

echo "--- Authentication ---"
# 1. Register
STATUS=$(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/register \
  -H "${CT}" -d "{\"email\":\"${TEST_EMAIL}\",\"password\":\"${TEST_PW}\",\"full_name\":\"Test Runner\",\"org_name\":\"TestRunnerOrg\"}")
chk "POST /auth/register" 201 "${STATUS}"
chk "POST /auth/register duplicate 409" 409 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/register \
  -H "${CT}" -d "{\"email\":\"${TEST_EMAIL}\",\"password\":\"${TEST_PW}\",\"full_name\":\"Dup\",\"org_name\":\"Dup\"}")
chk "POST /auth/register invalid 422" 422 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/register \
  -H "${CT}" -d '{"email":"notanemail","password":"x","org_name":""}')

# Login to get token for new user (no MFA)
LOGIN=$(curl -s -c /tmp/cgtest_cookies.txt -X POST ${BASE}/auth/login \
  -H "${CT}" -d "{\"email\":\"${TEST_EMAIL}\",\"password\":\"${TEST_PW}\"}" -D -)
STATUS=$(echo "${LOGIN}" | grep "^HTTP" | awk '{print $2}')
chk "POST /auth/login OK" 200 "${STATUS}"
TOKEN=$(echo "${LOGIN}" | tail -1 | python -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))" 2>/dev/null)
H="Authorization: Bearer ${TOKEN}"

chk "POST /auth/login wrong pw 401" 401 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/login \
  -H "${CT}" -d "{\"email\":\"${TEST_EMAIL}\",\"password\":\"wrongpw\"}")
chk "GET /auth/me" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/auth/me -H "${H}")
chk "GET /auth/me no token 401" 401 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/auth/me)
chk "GET /auth/me bad JWT 401" 401 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/auth/me -H "Authorization: Bearer invalid.token")
chk "POST /auth/refresh (cookie)" 200 $(curl -s -o /dev/null -w "%{http_code}" -b /tmp/cgtest_cookies.txt -X POST ${BASE}/auth/refresh)
chk "POST /auth/refresh no cookie 401" 401 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/refresh)
chk "POST /auth/mfa/setup" 200 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/mfa/setup -H "${H}")

echo ""
echo "--- Contracts ---"
chk "GET /contracts (empty)" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/contracts -H "${H}")

# Upload contract
UPLOAD=$(curl -s -X POST ${BASE}/contracts -H "${H}" \
  -F "file=@/tmp/test_contract.pdf;type=application/pdf" \
  -F "title=Test NDA Contract" -F "contract_type=nda" \
  -F "effective_date=2026-01-01" -F "expiry_date=2027-12-31" \
  -F "vendor_name=TestVendor" -F "departments=Legal")
CID=$(echo "${UPLOAD}" | python -c "import sys,json; print(json.load(sys.stdin).get('id',''))" 2>/dev/null)
chk "POST /contracts upload 201" 201 $(echo "${UPLOAD}" | python -c "import sys,json; d=json.load(sys.stdin); print('201' if 'id' in d else '500')" 2>/dev/null)
chk "POST /contracts bad contract_type 422" 422 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/contracts -H "${H}" \
  -F "file=@/tmp/test_contract.pdf;type=application/pdf" -F "title=Bad" -F "contract_type=badtype")
chk "POST /contracts bad date 422" 422 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/contracts -H "${H}" \
  -F "file=@/tmp/test_contract.pdf;type=application/pdf" -F "title=Bad" -F "effective_date=not-a-date")
chk "GET /contracts/{id}" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/contracts/${CID} -H "${H}")
chk "GET /contracts/{id} 404" 404 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/contracts/00000000-0000-0000-0000-000000000000 -H "${H}")
chk "PATCH /contracts/{id}" 200 $(curl -s -o /dev/null -w "%{http_code}" -X PATCH ${BASE}/contracts/${CID} \
  -H "${H}" -H "${CT}" -d '{"title":"Updated NDA Contract"}')
chk "GET /contracts/{id}/clauses" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/contracts/${CID}/clauses -H "${H}")

# Analysis
ANALYSIS=$(curl -s -X POST ${BASE}/contracts/${CID}/analysis -H "${H}" -H "${CT}" \
  -d '{"jurisdiction_ids":["11111111-1111-1111-1111-111111111111"],"run_name":"GDPR Check"}')
RUN_ID=$(echo "${ANALYSIS}" | python -c "import sys,json; print(json.load(sys.stdin).get('id',''))" 2>/dev/null)
chk "POST /contracts/{id}/analysis 202" 202 $(echo "${ANALYSIS}" | python -c "import sys,json; d=json.load(sys.stdin); print('202' if 'id' in d else '500')" 2>/dev/null)

echo ""
echo "--- Compliance Gaps (ACME admin token + seeded data) ---"
FIXED_CID="232bf9e3-614e-4639-bad7-6af2cb23c31d"
FIXED_RUN="8b1c6730-4b0b-4998-aac6-d0988a2be4c9"
FIXED_GAP="99999999-9999-9999-9999-000000000001"

chk "GET gaps" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  ${BASE}/contracts/${FIXED_CID}/analysis/${FIXED_RUN}/gaps -H "${AH}")
chk "PATCH gap status" 200 $(curl -s -o /dev/null -w "%{http_code}" -X PATCH \
  ${BASE}/contracts/${FIXED_CID}/analysis/${FIXED_RUN}/gaps/${FIXED_GAP} \
  -H "${AH}" -H "${CT}" -d '{"status":"accepted","attorney_note":"Confirmed"}')
chk "GET gap redline" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  ${BASE}/contracts/${FIXED_CID}/analysis/${FIXED_RUN}/gaps/${FIXED_GAP}/redline -H "${AH}")

echo ""
echo "--- Query & Reports ---"
chk "POST /contracts/{id}/query" 200 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/contracts/${CID}/query \
  -H "${H}" -H "${CT}" -d '{"query":"data protection obligations","top_k":5}')
chk "GET /contracts/{id}/query/history" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  ${BASE}/contracts/${CID}/query/history -H "${H}")

# Reports use ACME data (analysis run with gaps)
chk "GET reports/pdf" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  "${BASE}/contracts/${FIXED_CID}/reports/pdf?run_id=${FIXED_RUN}" -H "${AH}")
chk "GET reports/docx" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  "${BASE}/contracts/${FIXED_CID}/reports/docx?run_id=${FIXED_RUN}" -H "${AH}")
chk "POST reports/generate" 200 $(curl -s -o /dev/null -w "%{http_code}" -X POST \
  "${BASE}/contracts/${FIXED_CID}/reports/generate?run_id=${FIXED_RUN}" -H "${AH}")

echo ""
echo "--- Jurisdictions ---"
chk "GET /jurisdictions" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/jurisdictions -H "${H}")
chk "GET /jurisdictions?page=1&page_size=2" 200 $(curl -s -o /dev/null -w "%{http_code}" "${BASE}/jurisdictions?page=1&page_size=2" -H "${H}")
chk "GET /jurisdictions/{id}" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/jurisdictions/11111111-1111-1111-1111-111111111111 -H "${H}")
chk "GET /jurisdictions/{id}/rules" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/jurisdictions/11111111-1111-1111-1111-111111111111/rules -H "${H}")
chk "GET /jurisdictions/{id} 404" 404 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/jurisdictions/00000000-0000-0000-0000-000000000000 -H "${H}")

echo ""
echo "--- Tasks ---"
TASK=$(curl -s -X POST ${BASE}/tasks -H "${AH}" -H "${CT}" \
  -d "{\"contract_id\":\"${FIXED_CID}\",\"gap_id\":\"${FIXED_GAP}\",\"title\":\"Remediate DPA\",\"priority\":\"high\",\"due_date\":\"2026-06-01\"}")
TASK_ID=$(echo "${TASK}" | python -c "import sys,json; print(json.load(sys.stdin).get('id',''))" 2>/dev/null)
chk "POST /tasks 201" 201 $(echo "${TASK}" | python -c "import sys,json; d=json.load(sys.stdin); print('201' if 'id' in d else '500')" 2>/dev/null)
chk "GET /tasks" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/tasks -H "${AH}")
chk "PATCH /tasks/{id}" 200 $(curl -s -o /dev/null -w "%{http_code}" -X PATCH ${BASE}/tasks/${TASK_ID} \
  -H "${AH}" -H "${CT}" -d '{"status":"in_progress","instructions":"Draft addendum"}')

echo ""
echo "--- Analytics & Billing ---"
chk "GET /analytics/portfolio" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/analytics/portfolio -H "${H}")
chk "GET /billing/usage" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/billing/usage -H "${H}")
chk "POST /billing/subscribe" 200 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/billing/subscribe \
  -H "${H}" -H "${CT}" -d '{"plan":"professional"}')
chk "POST /billing/webhooks/stripe bad sig 400" 400 $(curl -s -o /dev/null -w "%{http_code}" \
  -X POST ${BASE}/billing/webhooks/stripe \
  -H "${CT}" -H "Stripe-Signature: t=1,v1=badsig" -d '{}')

echo ""
echo "--- Admin ---"
chk "GET /admin/tenants" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/admin/tenants -H "${AH}")
ORG_ID=$(curl -s ${BASE}/auth/me -H "${AH}" | python -c "import sys,json; print(json.load(sys.stdin).get('org_id',''))")
chk "PATCH /admin/tenants/{org_id}/quota" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  -X PATCH ${BASE}/admin/tenants/${ORG_ID}/quota \
  -H "${AH}" -H "${CT}" -d '{"contract_quota":50,"plan":"professional"}')
chk "POST /admin/jurisdictions" 201 $(curl -s -o /dev/null -w "%{http_code}" \
  -X POST ${BASE}/admin/jurisdictions -H "${AH}" -H "${CT}" \
  -d '{"name":"FinalTestJuris","region":"TEST","version":"1.0","effective_date":"2026-01-01"}')
chk "GET /admin/jurisdictions" 200 $(curl -s -o /dev/null -w "%{http_code}" ${BASE}/admin/jurisdictions -H "${AH}")

echo ""
echo "--- Security / Edge Cases ---"
VIEWER_TOKEN=$(curl -s -X POST ${BASE}/auth/login -H "${CT}" \
  -d '{"email":"viewer@other-corp.com","password":"ViewPass123!"}' \
  | python -c "import sys,json; print(json.load(sys.stdin).get('access_token',''))")
chk "Org isolation cross-org 404" 404 $(curl -s -o /dev/null -w "%{http_code}" \
  ${BASE}/contracts/232bf9e3-614e-4639-bad7-6af2cb23c31d -H "Authorization: Bearer ${VIEWER_TOKEN}")
chk "DELETE /contracts/{id}" 200 $(curl -s -o /dev/null -w "%{http_code}" \
  -X DELETE ${BASE}/contracts/${CID} -H "${H}")
chk "GET deleted contract 404" 404 $(curl -s -o /dev/null -w "%{http_code}" \
  ${BASE}/contracts/${CID} -H "${H}")
chk "POST /auth/logout" 200 $(curl -s -o /dev/null -w "%{http_code}" -X POST ${BASE}/auth/logout -H "${H}")

echo ""
echo "=========================================="
echo "  PASSED: ${pass}  |  FAILED: ${fail}  |  TOTAL: $((pass+fail))"
echo "=========================================="
