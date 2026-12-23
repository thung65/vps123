FROM python:3-slim

# Cài git để tải code từ GitHub
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Thay link repository GitHub của bạn vào đây
ARG REPO_URL=https://github.com/thung65/vps123/

# Tải repo vào thư mục tạm, chỉ copy các file .py sang /app rồi xóa thư mục tạm
RUN git clone --depth 1 ${REPO_URL} /tmp/repo \
    && find /tmp/repo -name "*.py" -exec cp --parents {} /tmp/py_only/ \; \
    && cp -r /tmp/py_only/tmp/repo/* /app/ \
    && rm -rf /tmp/repo /tmp/py_only

# Tìm file main.py (hoặc file .py bất kỳ nếu không có main.py) và chạy
CMD ["sh", "-c", "FILE=$(find . -name 'main.py' | head -n 1); [ -z \"$FILE\" ] && FILE=$(find . -name '*.py' | head -n 1); echo \"Dang chay: $FILE\"; python3 -u \"$FILE\""]
