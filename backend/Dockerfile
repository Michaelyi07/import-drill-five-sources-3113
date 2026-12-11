FROM python:3.11-slim

WORKDIR /srv
COPY backend/requirements.txt /srv/requirements.txt
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r /srv/requirements.txt

COPY alembic.ini /srv/alembic.ini
COPY alembic /srv/alembic
COPY backend /srv/backend
COPY tools /srv/tools
COPY data /srv/data
COPY tests /srv/tests
COPY pytest.ini /srv/pytest.ini
COPY scripts /srv/scripts
COPY docs /srv/docs
COPY verify_gates.py /srv/verify_gates.py
COPY README.md /srv/README.md
COPY verification_log.md /srv/verification_log.md
COPY evidence /srv/evidence

ENV IMPORT_DATA_DIR=/srv/data/samples
EXPOSE 8000
CMD ["bash", "/srv/scripts/entrypoint.sh"]
