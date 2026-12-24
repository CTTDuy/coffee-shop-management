#!/bin/sh
# Apache chạy bằng www-data nên cần quyền ghi vào thư mục ảnh.
chown www-data:www-data /var/www/html/upload 2>/dev/null || true
chmod 775 /var/www/html/upload 2>/dev/null || true
exec apache2-foreground
