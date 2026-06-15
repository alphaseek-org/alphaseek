FROM xflops/flame-executor-manager:v0.6.0

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    unzip \
    ca-certificates \
    gnupg \
    dbus \
    fonts-liberation \
    libasound2t64 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcairo2 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libglib2.0-0 \
    libgtk-3-0t64 \
    libnspr4 \
    libnss3 \
    libpango-1.0-0 \
    libvulkan1 \
    libx11-6 \
    libx11-xcb1 \
    libxcb1 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    procps \
    xdg-utils \
    && rm -rf /var/lib/apt/lists/*

ARG CHROME_VERSION=stable
RUN set -ex \
    && if [ "$CHROME_VERSION" = "stable" ]; then \
         CHROME_VERSION=$(wget -qO- https://googlechromelabs.github.io/chrome-for-testing/LATEST_RELEASE_STABLE); \
       fi \
    && ARCH=$(dpkg --print-architecture) \
    && if [ "$ARCH" = "amd64" ]; then PLATFORM="linux64"; else PLATFORM="linux-arm64"; fi \
    && wget -q "https://storage.googleapis.com/chrome-for-testing-public/${CHROME_VERSION}/${PLATFORM}/chrome-${PLATFORM}.zip" \
    && unzip -q chrome-${PLATFORM}.zip \
    && mv chrome-${PLATFORM} /opt/chrome \
    && ln -sf /opt/chrome/chrome /usr/bin/google-chrome \
    && ln -sf /opt/chrome/chrome /usr/bin/chromium \
    && rm chrome-${PLATFORM}.zip \
    && wget -q "https://storage.googleapis.com/chrome-for-testing-public/${CHROME_VERSION}/${PLATFORM}/chromedriver-${PLATFORM}.zip" \
    && unzip -q chromedriver-${PLATFORM}.zip \
    && mv chromedriver-${PLATFORM}/chromedriver /usr/bin/chromedriver \
    && chmod +x /usr/bin/chromedriver \
    && rm -rf chromedriver-${PLATFORM}* \
    && mkdir -p /tmp/.X11-unix \
    && chmod 1777 /tmp/.X11-unix

RUN google-chrome --version && chromedriver --version

ENV CHROME_BIN=/usr/bin/google-chrome
ENV CHROMEDRIVER_PATH=/usr/bin/chromedriver
ENV DBUS_SESSION_BUS_ADDRESS=/dev/null
