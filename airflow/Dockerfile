FROM apache/airflow:3.0.0
USER root
RUN mkdir -p /opt/airflow/state /opt/airflow/data /opt/airflow/hf /opt/project \
 && chown -R airflow /opt/airflow/state /opt/airflow/data /opt/airflow/hf
USER airflow
# CPU-only PyTorch keeps the image much smaller
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY airflow/requirements.txt /tmp/requirements-airflow.txt
RUN pip install --no-cache-dir -r /tmp/requirements-airflow.txt
