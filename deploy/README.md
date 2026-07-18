# Deploying MediMate to Alibaba Cloud

Two options. Option A (Function Compute) is what `s.yaml` automates and is the
recommended submission proof. Option B (ECS) is the fallback if FC gives trouble.

## Option A — Function Compute 3.0 (serverless, recommended)

1. **Build & push the image to Alibaba Cloud Container Registry (ACR):**

   ```bash
   # Create a namespace + repo in ACR console first (Personal Edition is free)
   docker build -t medimate .
   docker tag medimate registry.ap-southeast-1.aliyuncs.com/<namespace>/medimate:latest
   docker login registry.ap-southeast-1.aliyuncs.com
   docker push registry.ap-southeast-1.aliyuncs.com/<namespace>/medimate:latest
   ```

2. **Update `deploy/s.yaml`** — replace `<your-namespace>` with your ACR namespace.

3. **Deploy with Serverless Devs:**

   ```bash
   npm install -g @serverless-devs/s
   s config add --AccountID <id> --AccessKeyID <key> --AccessKeySecret <secret> -a default
   export DASHSCOPE_API_KEY=sk-...
   cd deploy && s deploy -y
   ```

4. The deploy output prints the public HTTP trigger URL — that's your live demo link.

## Option B — ECS (plain VM)

1. Create an ECS instance (ecs.t6 burstable is enough), Ubuntu 22.04, open port 9000
   in the security group.
2. On the instance:

   ```bash
   git clone <this repo> && cd medimate
   docker build -t medimate .
   docker run -d -p 9000:9000 -v /opt/medimate-data:/data \
     -e DASHSCOPE_API_KEY=sk-... --restart unless-stopped medimate
   ```

## Local development

```bash
pip install -r requirements.txt
copy .env.example .env   # then fill in DASHSCOPE_API_KEY
uvicorn app.main:app --reload --port 9000
```

Open http://localhost:9000
