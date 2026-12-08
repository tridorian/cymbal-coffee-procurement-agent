#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
#
# Pre-flight validation script for deploying and registering the Cymbal Coffee
# Compliance & Packaging Workbench MCP App in Gemini Enterprise.
#
# Validates:
#   1. GCP Organization Policies affecting Gemini Enterprise Custom MCP connectors
#   2. Cloud Run service security (--no-allow-unauthenticated + Discovery Engine SA invoker)
#   3. Gemini Enterprise app & Custom MCP Server Data Store readiness

set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-gemini-ent-playground}"
PROJECT_NUMBER="${GCP_PROJECT_NUMBER:-536372737225}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="${CLOUD_RUN_SERVICE:-cymbal-compliance-mcp}"
GE_APP_ID="${GE_APP_ID:-cymbal-coffee-ge_1795523894616}"
GE_LOCATION="${GE_LOCATION:-global}"
DISCOVERY_ENGINE_SA="service-${PROJECT_NUMBER}@gcp-sa-discoveryengine.iam.gserviceaccount.com"

PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0

pass() {
  echo "[PASS] $1"
  PASS_COUNT=$((PASS_COUNT + 1))
}

warn() {
  echo "[WARN] $1"
  WARN_COUNT=$((WARN_COUNT + 1))
}

fail() {
  echo "[FAIL] $1"
  FAIL_COUNT=$((FAIL_COUNT + 1))
}

echo "========================================================================"
echo " Cymbal Compliance MCP App — GCP Org Policy & Gemini Enterprise Check"
echo " Project: ${PROJECT_ID} (${PROJECT_NUMBER}) | Region: ${REGION}"
echo " Service: ${SERVICE_NAME} | GE App: ${GE_APP_ID}"
echo "========================================================================"

if ! command -v gcloud >/dev/null 2>&1; then
  fail "gcloud CLI not found in PATH."
  exit 1
fi

echo ""
echo "--- 1. Checking GCP Organization Policies ---"
ORG_CONSTRAINTS=(
  "discoveryengine.managed.disableCustomMcpServerConnector"
  "discoveryengine.allowedEgressFqdns"
  "discoveryengine.allowedDataSources"
)

for constraint in "${ORG_CONSTRAINTS[@]}"; do
  echo "Inspecting org policy: constraints/${constraint}"
  if output=$(gcloud org-policies describe "constraints/${constraint}" \
      --project="${PROJECT_ID}" --effective --format="json" 2>&1); then
    if [[ "${constraint}" == "discoveryengine.managed.disableCustomMcpServerConnector" ]]; then
      if grep -q '"enforce": true' <<< "${output}"; then
        fail "constraints/${constraint} is ENFORCED (Custom MCP Server connectors are blocked in ${PROJECT_ID})."
      else
        pass "constraints/${constraint} is NOT blocking Custom MCP Server connectors."
      fi
    else
      if grep -q '"allowAll": false' <<< "${output}" || grep -q '"allowedValues"' <<< "${output}"; then
        warn "constraints/${constraint} has explicit restrictions; verify your Cloud Run FQDN and Custom MCP data source are allowlisted."
      else
        pass "constraints/${constraint} has no restrictive allowlist blocking Cloud Run MCP egress."
      fi
    fi
  else
    if grep -qiE "NOT_FOUND|does not exist" <<< "${output}"; then
      pass "constraints/${constraint} is not restricted (default allow)."
    else
      warn "Could not read constraints/${constraint} (check roles/orgpolicy.policyViewer): ${output}"
    fi
  fi
done

echo ""
echo "--- 2. Checking Cloud Run Service & Layer 1 IAM ---"
if service_json=$(gcloud run services describe "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" --region="${REGION}" --format="json" 2>&1); then
  service_url=$(gcloud run services describe "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")
  pass "Cloud Run service '${SERVICE_NAME}' exists at ${service_url}"

  if policy_json=$(gcloud run services get-iam-policy "${SERVICE_NAME}" \
      --project="${PROJECT_ID}" --region="${REGION}" --format="json" 2>&1); then
    if grep -q '"allUsers"' <<< "${policy_json}"; then
      fail "Cloud Run service '${SERVICE_NAME}' allows unauthenticated allUsers! Must use --no-allow-unauthenticated."
    else
      pass "Cloud Run service '${SERVICE_NAME}' enforces Layer 1 IAM (no allUsers binding)."
    fi

    if grep -q "serviceAccount:${DISCOVERY_ENGINE_SA}" <<< "${policy_json}"; then
      pass "Discovery Engine service agent (${DISCOVERY_ENGINE_SA}) has IAM binding on ${SERVICE_NAME}."
    else
      fail "Discovery Engine service agent (${DISCOVERY_ENGINE_SA}) is missing roles/run.invoker on ${SERVICE_NAME}."
      echo "       Fix: gcloud run services add-iam-policy-binding ${SERVICE_NAME} --project=${PROJECT_ID} --region=${REGION} --member=serviceAccount:${DISCOVERY_ENGINE_SA} --role=roles/run.invoker"
    fi
  else
    warn "Unable to inspect Cloud Run IAM policy: ${policy_json}"
  fi
else
  warn "Cloud Run service '${SERVICE_NAME}' is not yet deployed in ${PROJECT_ID}/${REGION}. Deploy via deploy-compliance-mcp.yml first."
fi

echo ""
echo "--- 3. Checking Gemini Enterprise App & Discovery Engine API Readiness ---"
if gcloud services list --enabled --project="${PROJECT_ID}" \
    --filter="name:discoveryengine.googleapis.com" --format="value(name)" | grep -q "discoveryengine.googleapis.com"; then
  pass "discoveryengine.googleapis.com API is enabled on ${PROJECT_ID}."
else
  fail "discoveryengine.googleapis.com API is NOT enabled on ${PROJECT_ID}."
fi

if access_token=$(gcloud auth print-access-token 2>/dev/null); then
  ge_endpoint="https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_NUMBER}/locations/${GE_LOCATION}/collections/default_collection/engines/${GE_APP_ID}"
  http_code=$(curl -s -o /dev/null -w "%{http_code}" \
    -H "Authorization: Bearer ${access_token}" \
    -H "X-Goog-User-Project: ${PROJECT_ID}" \
    "${ge_endpoint}" || true)
  if [[ "${http_code}" == "200" ]]; then
    pass "Gemini Enterprise app '${GE_APP_ID}' is reachable (HTTP 200)."
  else
    warn "Gemini Enterprise app lookup returned HTTP ${http_code} for '${GE_APP_ID}' (verify permissions or app location)."
  fi
else
  warn "Could not mint access token to probe Gemini Enterprise engine API."
fi

echo ""
echo "========================================================================"
echo " Summary: ${PASS_COUNT} passed | ${WARN_COUNT} warnings | ${FAIL_COUNT} failures"
echo "========================================================================"

if [[ "${FAIL_COUNT}" -gt 0 ]]; then
  exit 1
fi
