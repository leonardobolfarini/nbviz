import logging
import os
import shutil
from datetime import datetime, timedelta, timezone
from uuid import UUID

from main import app
from src.extensions.database import db
from src.models.users import Analyses
from src.utils.constants import (
    HEADER_SCOPUS,
    HEADER_WOS,
    OPENALEX_TO_SCOPUS,
    OUTPUT_FOLDER,
    SCOPUS_TO_OPENALEX,
    SCOPUS_TO_WOS,
    WOS_TO_SCOPUS,
)
from src.utils.openalex_key import decrypt_openalex_key
from src.utils.downloads import ensure_zip
from src.utils.timing import identify_analysis, measure, timed

import nbviz_scientometric_tools as st
import polars as pl

logger = logging.getLogger(__name__)


def prepare_download_zip(path):
    try:
        ensure_zip(path)
    except OSError:
        # Keep the original result available if an archive cannot be prepared.
        logger.exception("Could not prepare compressed download")


@timed("tesauro_worker", analysis_id=True)
def process_thesaurus(
    analysis_id, data_path, thesaurus_path, database, input_folder, keywords_path=None
):
    with app.app_context():
        try:
            analysis = db.session.get(Analyses, UUID(analysis_id))
            if analysis is None:
                return
            analysis.status = "processing"
            db.session.commit()
            with measure(
                "tesauro", "leitura_e_padronizacao", analise=analysis_id, base=database
            ):
                df = data_path
                if thesaurus_path:
                    with open(thesaurus_path, "rb") as thesaurus_file:
                        df = st.authors_standardization(df, database, thesaurus_file)
                if keywords_path:
                    with open(keywords_path, "rb") as keywords_file:
                        df = st.keywords_standardization(df, database, keywords_file)
            os.makedirs(OUTPUT_FOLDER, exist_ok=True)
            extension = "txt" if database == "wos" else "csv"
            output_name = f"tesauro_padronizado_{analysis.id}.{extension}"
            with measure(
                "tesauro", "gravacao", analise=analysis_id, registros=df.height
            ):
                df.write_csv(
                    os.path.join(OUTPUT_FOLDER, output_name),
                    separator="\t" if database == "wos" else ",",
                )
            with measure("download", "preparar_zip", analise=analysis_id):
                prepare_download_zip(os.path.join(OUTPUT_FOLDER, output_name))
            analysis.download_url = f"/download/{output_name}"
            completed_at = datetime.now(timezone.utc)
            analysis.created_at = completed_at
            analysis.expires_at = completed_at + timedelta(hours=3)
            analysis.status = "finished"
            db.session.commit()
        except Exception:
            db.session.rollback()
            failed = db.session.get(Analyses, UUID(analysis_id))
            if failed is not None:
                failed.status = "error"
                db.session.commit()
            logger.exception("Thesaurus processing failed for analysis %s", analysis_id)
            raise
        finally:
            shutil.rmtree(input_folder, ignore_errors=True)


@timed("mesclagem_worker", analysis_id=True)
def process_analysis(
    analysis_id: str,
    scopus_path: str | None,
    wos_path: str | None,
    openalex_search: str | None,
    output_format: str,
    limit: int | None,
    input_folder: str,
    full_references: bool = False,
) -> None:
    with app.app_context():
        analysis = db.session.get(Analyses, UUID(analysis_id))
        if analysis is None:
            logger.warning("Queued analysis %s no longer exists", analysis_id)
            return

        identify_analysis(title=analysis.title, analysis_id=analysis_id)
        analysis.status = "processing"
        db.session.commit()

        try:
            dfs_to_concat = []

            if scopus_path:
                with measure("mesclagem", "leitura_scopus", analise=analysis_id):
                    with open(scopus_path, "rb") as scopus_file:
                        scopus_df = st.read_scopus_file(scopus_file.read())
                with measure(
                    "mesclagem",
                    "tratamento_scopus",
                    analise=analysis_id,
                    registros=scopus_df.height,
                ):
                    scopus_df = st.keep_columns(scopus_df, HEADER_SCOPUS)
                    dfs_to_concat.append(
                        st.process_scopus_data(scopus_df, HEADER_SCOPUS)
                    )

            if wos_path:
                with measure("mesclagem", "leitura_wos", analise=analysis_id):
                    with open(wos_path, "rb") as wos_file:
                        wos_df = st.read_wos_file(wos_file)
                with measure(
                    "mesclagem",
                    "tratamento_wos",
                    analise=analysis_id,
                    registros=wos_df.height,
                ):
                    wos_df = st.keep_columns(wos_df, HEADER_WOS)
                    wos_df = st.process_wos_data(wos_df, HEADER_WOS)
                    dfs_to_concat.append(wos_df.rename(WOS_TO_SCOPUS))

            if openalex_search:
                encrypted_key = analysis.user.openalex_api_key_encrypted
                if not encrypted_key:
                    raise ValueError("OpenAlex API key is required.")
                key = decrypt_openalex_key(encrypted_key)
                try:
                    with measure("mesclagem", "consulta_openalex", analise=analysis_id):
                        openalex_df = st.fetch_openalex_works(
                            openalex_search, key, limit=limit, full_references=full_references
                        )
                except Exception:
                    # The client may include the API key in an exception URL.
                    raise RuntimeError("OpenAlex search failed") from None
                if openalex_df.is_empty():
                    openalex_df = pl.DataFrame(
                        schema={**{column: pl.String for column in OPENALEX_TO_SCOPUS}, "_database": pl.String}
                    )
                dfs_to_concat.append(openalex_df.rename(OPENALEX_TO_SCOPUS))

            if not dfs_to_concat:
                raise ValueError("At least one data source is required.")

            if output_format in {"scopus", "openalex"}:
                configs = {
                    "separator": ",",
                    "quote_char": '"',
                    "quote_style": "always",
                }
                extension = "csv"
            elif output_format == "wos":
                configs = {"separator": "\t"}
                extension = "txt"
            else:
                raise ValueError("Unsupported output format.")

            with measure(
                "mesclagem",
                "fusao_desduplicacao",
                analise=analysis_id,
                registros=sum(df.height for df in dfs_to_concat),
            ):
                merged_data, removed_merged_data, venn_df = st.merge_and_process(
                    dfs_to_concat,
                    ["Title", "Year", "Document Type"],
                )

            if output_format == "wos":
                merged_data = merged_data.rename(SCOPUS_TO_WOS)
                removed_merged_data = removed_merged_data.rename(SCOPUS_TO_WOS)
            elif output_format == "openalex":
                merged_data = merged_data.rename(SCOPUS_TO_OPENALEX)
                removed_merged_data = removed_merged_data.rename(SCOPUS_TO_OPENALEX)

            os.makedirs(OUTPUT_FOLDER, exist_ok=True)
            output_name = f"all_in_one_{analysis.id}.{extension}"
            removed_name = f"removed_{analysis.id}.{extension}"
            with measure(
                "mesclagem",
                "gravacao",
                analise=analysis_id,
                registros=merged_data.height,
                removidos=removed_merged_data.height,
                formato=output_format,
            ):
                merged_data.write_csv(
                    os.path.join(OUTPUT_FOLDER, output_name), **configs
                )
                removed_merged_data.write_csv(
                    os.path.join(OUTPUT_FOLDER, removed_name), **configs
                )

            with measure("download", "preparar_zip", analise=analysis_id):
                prepare_download_zip(os.path.join(OUTPUT_FOLDER, output_name))
                prepare_download_zip(os.path.join(OUTPUT_FOLDER, removed_name))
            analysis.download_url = f"/download/{output_name}"
            analysis.removed_url = f"/download/{removed_name}"
            analysis.venn = venn_df.to_dicts()
            completed_at = datetime.now(timezone.utc)
            analysis.created_at = completed_at
            analysis.expires_at = completed_at + timedelta(hours=3)
            analysis.status = "finished"
            db.session.commit()
        except Exception:
            db.session.rollback()
            failed_analysis = db.session.get(Analyses, UUID(analysis_id))
            if failed_analysis is not None:
                failed_analysis.status = "error"
                db.session.commit()
            logger.exception("Processing failed for analysis %s", analysis_id)
            raise
        finally:
            shutil.rmtree(input_folder, ignore_errors=True)
