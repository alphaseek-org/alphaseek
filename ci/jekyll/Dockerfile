FROM ruby:3.3-slim

ARG SIDEY_REPO=https://github.com/ronv/sidey.git
ARG SIDEY_REF=master

WORKDIR /opt/sidey

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        ca-certificates \
        git \
        pkg-config \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch "${SIDEY_REF}" "${SIDEY_REPO}" . \
    && rm -f Gemfile.lock \
    && bundle add webrick \
    && bundle install \
    && rm -rf /root/.bundle/cache /usr/local/bundle/cache

WORKDIR /srv/jekyll

ENV BUNDLE_GEMFILE=/opt/sidey/Gemfile

EXPOSE 4000

CMD ["bundle", "exec", "jekyll", "serve", "--source", "/srv/jekyll", "--destination", "/srv/jekyll/_site", "--host", "0.0.0.0", "--port", "4000", "--watch", "--force_polling"]
