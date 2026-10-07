# Nightly backup: pg_dump + storage tarball, encrypted with age, rotated, copied with rclone.
FROM postgres:18.6-alpine
RUN apk add --no-cache age rclone tini \
 && addgroup -S backup && adduser -S -G backup -u 10002 backup
COPY backup.sh restore.sh /usr/local/bin/
RUN chmod 0755 /usr/local/bin/backup.sh /usr/local/bin/restore.sh
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["backup.sh", "daemon"]
