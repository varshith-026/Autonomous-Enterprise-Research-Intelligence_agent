# Deploy Meridian on AWS EC2

Amazon Linux 2023, 1 vCPU / 2 GB is enough for the default hashed embeddings.

## 1. Launch

- AMI: Amazon Linux 2023
- Security group: inbound TCP 22 (your IP) and TCP 80 / 8000 (desk)
- User data: `deploy/user-data.sh`

## 2. Manual install

```bash
sudo dnf update -y
sudo dnf install -y git python3.12 python3.12-pip
git clone https://github.com/<you>/meridian.git /opt/meridian
cd /opt/meridian
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo cp deploy/meridian.service /etc/systemd/system/meridian.service
sudo systemctl enable --now meridian
```

Docker alternative:

```bash
sudo dnf install -y docker
sudo systemctl enable --now docker
sudo docker compose up -d --build
```

## 3. Check

```bash
curl -s http://127.0.0.1:8000/health
curl -N -H "Content-Type: application/json" \
  -d '{"goal":"Analyze competitor pricing and security compliance across top 3 European fintech APIs"}' \
  http://127.0.0.1:8000/api/investigate
```

Open `http://<public-ip>:8000/` for the desk UI. Put nginx or an ALB in front for TLS.
