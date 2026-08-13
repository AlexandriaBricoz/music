#!/usr/bin/env bash
# Команды для копирования в веб-консоль Timeweb (под root@77.95.201.30).
# Открыть файл в редакторе или: cat deploy/install-ssh-key-on-server.sh
# Скопировать ОДИН из вариантов ниже и вставить в консоль сервера.

# ============================================================
# ВАРИАНТ 1 (рекомендуется) — однострочник, не ломается ни при каких отступах
# ============================================================

mkdir -p ~/.ssh && chmod 700 ~/.ssh && echo 'ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQCwQQex5gpG796xbzE0X0pTCiJ1Qg4tP4AUV0md7I+fDS4gD16KeiWOb9kiFjI9xbSe0GN4z040RkQsRM3tSZ5lqEx5NAX72zL7wowkM6509tR2JxiMg7J9OuIeFkt2EEV7p1PnQTEQ3PpM7wWpLIzhE+OCmKfF4kEtOhzZhAnrCMD02Yi/gv5hEKyXjaf2kv+EmJxp+zuY2fPeeyg0LmUT6aYS76etK3U3aoW1Zgo9simLKZUAcVuJy7/FPHj5CbOw8NjySR1dmJp3spzPGm5bcnW7K3yHIERfBTrS/M4pCEKj+3rilGNfilgTPw7Nvs08/BGWA6gGy3Uh96sYqubvnlZFjEP7UO2tynhSf6H00QYZFgO/sjvgUIDeyWQWA+R+gBVGzqSJlDpR2ejK2y66k+1L/cLaF4a0c3lCraIyjgI6oQs24RRBfzN8u0/R2IjMgnNNE31JdgQnY8/DO9M1ZbrFu2rjovjVXeIEUuo/9cEUz56xnrWvfNrva6qF3Ox/iy2xiSFwCNNtX1fhEG39c+1Yp6TZhtiejbcWkiMYTWzK8b8GsFVy98PFJEqPpppDizJCvI5aLic92lMQvffSsj+trnMRyA8pAGdTR9eH5MeOKkRb9V5maVK1pfval7TcY+sYIfLnuA90FLbJhV/hwkI7N1lpFw9SOor9JURkPQ== alexandriabricoz@gmail.com' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && echo "DONE"

# ============================================================
# ВАРИАНТ 2 — heredoc (если первый не сработал по какой-то причине)
# ============================================================

# mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys << 'EOF'
# ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQCwQQex5gpG796xbzE0X0pTCiJ1Qg4tP4AUV0md7I+fDS4gD16KeiWOb9kiFjI9xbSe0GN4z040RkQsRM3tSZ5lqEx5NAX72zL7wowkM6509tR2JxiMg7J9OuIeFkt2EEV7p1PnQTEQ3PpM7wWpLIzhE+OCmKfF4kEtOhzZhAnrCMD02Yi/gv5hEKyXjaf2kv+EmJxp+zuY2fPeeyg0LmUT6aYS76etK3U3aoW1Zgo9simLKZUAcVuJy7/FPHj5CbOw8NjySR1dmJp3spzPGm5bcnW7K3yHIERfBTrS/M4pCEKj+3rilGNfilgTPw7Nvs08/BGWA6gGy3Uh96sYqubvnlZFjEP7UO2tynhSf6H00QYZFgO/sjvgUIDeyWQWA+R+gBVGzqSJlDpR2ejK2y66k+1L/cLaF4a0c3lCraIyjgI6oQs24RRBfzN8u0/R2IjMgnNNE31JdgQnY8/DO9M1ZbrFu2rjovjVXeIEUuo/9cEUz56xnrWvfNrva6qF3Ox/iy2xiSFwCNNtX1fhEG39c+1Yp6TZhtiejbcWkiMYTWzK8b8GsFVy98PFJEqPpppDizJCvI5aLic92lMQvffSsj+trnMRyA8pAGdTR9eH5MeOKkRb9V5maVK1pfval7TcY+sYIfLnuA90FLbJhV/hwkI7N1lpFw9SOor9JURkPQ== alexandriabricoz@gmail.com
# EOF
# chmod 600 ~/.ssh/authorized_keys && echo "DONE"
