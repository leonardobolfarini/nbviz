import os
import shutil
import uuid

from dotenv import load_dotenv
from flask import Blueprint, current_app, jsonify, make_response, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from src.extensions.database import db
from src.extensions.queue import processing_queue
from src.models.users import Analyses, Users
from src.utils.constants import (
    INPUT_FOLDER,
    OUTPUT_FOLDER,
)
from src.utils.timing import identify_analysis, measure, timed
from src.utils.downloads import ensure_zip

import nbviz_scientometric_tools as st

load_dotenv()
files_bp = Blueprint("files", __name__)


@files_bp.route("/standardize_authors", methods=["POST"])
@jwt_required()
@timed("envio_tesauro")
def standardize_authors():
    bibliographic_file = request.files.get("file")
    thesaurus_file = request.files.get("authorsThesaurusFile") or request.files.get("thesaurusFile")
    keywords_file = request.files.get("keywordsThesaurusFile")
    database = request.form.get("databaseType")

    if not bibliographic_file or not (thesaurus_file or keywords_file):
        return jsonify({"message": "Envie o arquivo bibliográfico e ao menos um tesauro."}), 400
    if database not in {"scopus", "wos"}:
        return jsonify({"message": "databaseType deve ser 'scopus' ou 'wos'."}), 400

    user = db.session.scalars(
        db.select(Users).where(Users.email == get_jwt_identity())
    ).one()
    analysis = None
    input_folder = None

    try:
        for uploaded in (thesaurus_file, keywords_file):
            if uploaded:
                st.read_tesauro(uploaded)
                uploaded.seek(0)
        analysis = Analyses(
            title="Tesauro de autores e palavras-chave",
            used_bases=["Scopus" if database == "scopus" else "Web of Science"],
            user_id=user.id,
        )
        db.session.add(analysis)
        db.session.commit()

        input_folder = os.path.join(INPUT_FOLDER, str(analysis.id))
        os.makedirs(input_folder, exist_ok=True)

        data_path = os.path.join(input_folder, "bibliographic")
        thesaurus_path = os.path.join(input_folder, "thesaurus") if thesaurus_file else None
        keywords_path = os.path.join(input_folder, "keywords_thesaurus") if keywords_file else None

        bibliographic_file.save(data_path)
        if thesaurus_file:
            thesaurus_file.save(thesaurus_path)
        if keywords_file:
            keywords_file.save(keywords_path)

        job = processing_queue.enqueue(
            "src.tasks.processing.process_thesaurus",
            str(analysis.id),
            data_path,
            thesaurus_path,
            database,
            input_folder,
            keywords_path,
        )

        return jsonify(
            {"id": str(analysis.id), "job_id": job.id, "status": analysis.status}
        ), 202
    except (ValueError, UnicodeDecodeError) as error:
        return jsonify({"message": str(error)}), 400
    except Exception:
        current_app.logger.exception("Não foi possível enfileirar o tesauro")
        db.session.rollback()
        if analysis is not None:
            failed = db.session.get(Analyses, analysis.id)

            if failed is not None:
                failed.status = "error"
                db.session.commit()
        if input_folder:
            shutil.rmtree(input_folder, ignore_errors=True)
        return jsonify(
            {"message": "Não foi possível enviar o tesauro para processamento."}
        ), 500


@files_bp.route("/analyses/<analysis_id>", methods=["GET"])
@jwt_required()
def get_analysis(analysis_id):
    current_user = get_jwt_identity()
    user = db.session.scalars(db.select(Users).where(Users.email == current_user)).one()

    try:
        analyse = db.session.get(Analyses, uuid.UUID(analysis_id))
    except ValueError:
        return jsonify({"message": "Invalid analysis id."}), 400

    if analyse is None or analyse.user_id != user.id:
        return jsonify({"message": "Analysis not found."}), 404

    return jsonify(analyse.to_dict())


@files_bp.route("/download/<file_name>", methods=["GET"])
def download_file(file_name):
    path = os.path.join(OUTPUT_FOLDER, file_name)
    if not os.path.exists(path):
        return jsonify({"message": "Arquivo não encontrado ou expirado."}), 404

    if request.args.get("format") == "zip":
        with measure("download", "compactacao", arquivo=file_name):
            path = ensure_zip(path)
        file_name = f"{file_name}.zip"

    resp = send_file(path, as_attachment=True, download_name=file_name, conditional=True)
    resp.headers.add("Access-Control-Expose-Headers", "Content-Disposition")
    return resp


@files_bp.route("/unify_files", methods=["POST"])
@timed("unificacao")
def merge_same_base_files():
    if "files" not in request.files:
        return jsonify(
            {"message": "O parâmetro 'files' é requerido no corpo da requisição."}
        ), 400

    files = request.files.getlist("files")
    database = request.form.get("databaseType")

    with measure("unificacao", "leitura", base=database, arquivos=len(files)):
        if database == "wos":
            dfs = [st.read_wos_file(f) for f in files]
            file_name = f"wos_concat_{uuid.uuid4()}.txt"
            configs = {"separator": "\t"}
        elif database == "scopus":
            dfs = [st.read_scopus_file(f) for f in files]
            file_name = f"scopus_concat_{uuid.uuid4()}.csv"
            configs = {"separator": ","}
        else:
            return jsonify({"message": "Not implemented yet."}), 500

    output = os.path.join(OUTPUT_FOLDER, file_name)
    lazyframes = [df.lazy() for df in dfs]
    concat = st.merge_same_database(lazyframes)
    with measure("unificacao", "uniao_e_gravacao", base=database, registros=sum(df.height for df in dfs)):
        concat.sink_csv(output, **configs)

    return jsonify(
        {
            "download_url": f"/download/{file_name}",
            "file_name": file_name,
        }
    )


@files_bp.route("/process", methods=["POST"])
@jwt_required()
@timed("envio_mesclagem")
def process_files():
    # Accessing request.form parses the multipart body and may wait for upload.
    with measure("envio_mesclagem", "recebimento_e_leitura_multipart", bytes=request.content_length or 0):
        analyse_title = request.form.get("title")
        scopus_file = request.files.get("scopusFile")
        wos_file = request.files.get("wosFile")
        openalex_search = (request.form.get("searchTerm") or "").strip() or None
        output_format = request.form.get("outputFormat")
        limit = request.form.get("limit", type=int)
        full_references = request.form.get("fullReferences") == "true"
        identify_analysis(title=analyse_title)

    if not output_format:
        current_app.logger.warning(
            "Envio de processamento sem formato de saída: content_type=%s content_length=%s",
            request.mimetype,
            request.content_length,
        )
        return jsonify({"message": "Não foi possível ler o formato de saída. Verifique o envio e tente novamente."}), 400
    if output_format not in {"scopus", "openalex", "wos"}:
        return make_response(jsonify({"message": "Unsupported output format."}), 400)

    source_count = sum(
        bool(source) for source in (scopus_file, wos_file, openalex_search)
    )
    if source_count == 0:
        return jsonify({"message": "Selecione pelo menos uma fonte de dados."}), 400

    with measure("envio_mesclagem", "usuario"):
        current_user = get_jwt_identity()
        user = db.session.scalars(db.select(Users).where(Users.email == current_user)).one()

    if openalex_search and not user.openalex_api_key_encrypted:
        return make_response(jsonify({"message": "OpenAlex API key is required."}), 400)

    used_bases = []
    if scopus_file:
        used_bases.append("Scopus")
    if wos_file:
        used_bases.append("Web of Science")
    if openalex_search:
        used_bases.append("OpenAlex")

    analyse = None
    input_folder = None
    try:
        analyse = Analyses(
            title=analyse_title,
            used_bases=used_bases,
            user_id=user.id,
        )
        with measure("envio_mesclagem", "registro_banco"):
            db.session.add(analyse)
            db.session.commit()
            identify_analysis(analysis_id=analyse.id)

        input_folder = os.path.join(INPUT_FOLDER, str(analyse.id))
        os.makedirs(input_folder, exist_ok=True)

        scopus_path = None
        if scopus_file:
            scopus_path = os.path.join(input_folder, "scopus")
            with measure("envio_mesclagem", "salvar_scopus", analise=analyse.id):
                scopus_file.save(scopus_path, buffer_size=1024 * 1024)

        wos_path = None
        if wos_file:
            wos_path = os.path.join(input_folder, "wos")
            with measure("envio_mesclagem", "salvar_wos", analise=analyse.id):
                wos_file.save(wos_path, buffer_size=1024 * 1024)

        with measure("envio_mesclagem", "entrada_na_fila", analise=analyse.id):
            job = processing_queue.enqueue(
                "src.tasks.processing.process_analysis",
                str(analyse.id),
                scopus_path,
                wos_path,
                openalex_search,
                output_format,
                limit,
                input_folder,
                full_references,
                job_timeout=86400 if full_references and openalex_search else 600,
            )
        return make_response(
            jsonify(
                {
                    "id": str(analyse.id),
                    "job_id": job.id,
                    "status": analyse.status,
                }
            ),
            202,
        )

    except Exception as e:
        db.session.rollback()
        if analyse is not None:
            failed_analysis = db.session.get(Analyses, analyse.id)
            if failed_analysis is not None:
                failed_analysis.status = "error"
                db.session.commit()
        if input_folder:
            shutil.rmtree(input_folder, ignore_errors=True)
        return make_response(
            jsonify({"message": f"Error trying to concat the files: {str(e)}"}), 500
        )
