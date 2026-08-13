#!/usr/bin/env bash
# ВСЕ КОМАНДЫ НИЖЕ — ДЛЯ КОПИРОВАНИЯ В ВЕБ-КОНСОЛЬ TIMEWEB.
# Ключ разбит на короткие куски, чтобы веб-консоль не разорвала строку при вставке.
# Скопируй БЛОК ЦЕЛИКОМ (от > до echo DONE) и вставь в консоль сервера.

> ~/.ssh/authorized_keys
printf '%s' 'ssh-rsa ' >> ~/.ssh/authorized_keys
printf '%s' 'AAAAB3NzaC1yc2EAAAADAQABAAACAQCwQQex5gpG796xbzE0X0pTCiJ1Qg4tP4AUV0md7I+fDS4gD16KeiWOb9kiFjI9xbSe0GN4z040RkQsRM3tSZ5lqEx5NAX72zL7wowkM6509tR2JxiMg7J9OuIeFkt2EEV7' >> ~/.ssh/authorized_keys
printf '%s' 'p1PnQTEQ3PpM7wWpLIzhE+OCmKfF4kEtOhzZhAnrCMD02Yi/gv5hEKyXjaf2kv+EmJxp+zuY2fPeeyg0LmUT6aYS76etK3U3aoW1Zgo9simLKZUAcVuJy7/FPHj5CbOw8NjySR1dmJp3spzPGm5bcnW7K3yHIERfBTrS' >> ~/.ssh/authorized_keys
printf '%s' '/M4pCEKj+3rilGNfilgTPw7Nvs08/BGWA6gGy3Uh96sYqubvnlZFjEP7UO2tynhSf6H00QYZFgO/sjvgUIDeyWQWA+R+gBVGzqSJlDpR2ejK2y66k+1L/cLaF4a0c3lCraIyjgI6oQs24RRBfzN8u0/R2IjMgnNN' >> ~/.ssh/authorized_keys
printf '%s' 'E31JdgQnY8/DO9M1ZbrFu2rjovjVXeIEUuo/9cEUz56xnrWvfNrva6qF3Ox/iy2xiSFwCNNtX1fhEG39c+1Yp6TZhtiejbcWkiMYTWzK8b8GsFVy98PFJEqPpppDizJCvI5aLic92lMQvffSsj+trnMRyA8pAGdTR9eH5' >> ~/.ssh/authorized_keys
printf '%s' 'MeOKkRb9V5maVK1pfval7TcY+sYIfLnuA90FLbJhV/hwkI7N1lpFw9SOor9JURkPQ==' >> ~/.ssh/authorized_keys
printf ' %s\n' 'alexandriabricoz@gmail.com' >> ~/.ssh/authorized_keys
chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys
echo "size=$(wc -c < ~/.ssh/authorized_keys) fields=$(awk '{print NF}' ~/.ssh/authorized_keys)"
echo DONE
