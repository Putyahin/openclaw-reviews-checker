FROM coollabsio/openclaw:latest

# Example: install extra tools the agent can use
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    jq \
    git \
 && rm -rf /var/lib/apt/lists/*

# Remove the browser location block from the nginx config template (no browser sidecar in this deployment)
RUN python3 -c "import re,sys; s=open('/app/scripts/entrypoint.sh').read(); s=re.sub(r'\n\s*# Browser sidecar proxy.*?proxy_send_timeout 86400s;\n\s*\}','',s,flags=re.DOTALL); open('/app/scripts/entrypoint.sh','w').write(s)"

