FROM php:8.3-apache
RUN docker-php-ext-install pdo_mysql
COPY docker/php.ini /usr/local/etc/php/conf.d/app.ini
COPY docker/apache.conf /etc/apache2/conf-enabled/app.conf
COPY docker/start.sh /usr/local/bin/start-app
COPY src /var/www/src
COPY public /var/www/html
RUN chmod +x /usr/local/bin/start-app
CMD ["start-app"]
