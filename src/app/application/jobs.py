from pathlib import Path

from ..adapters import create_default_registry
from ..adapters.local_converter import FfmpegConverter
from ..domain.errors import describe_error
from ..domain.models import BatchResult, OutputFormat
from ..utils.logging import reset_download_log, write_download_log, write_error_log


def run_download_batch(urls, output_dir, output_format: OutputFormat, report):
    registry = create_default_registry()
    result = BatchResult()
    reset_download_log()
    write_download_log(
        f"Starting download batch: {len(urls)} URL(s), format={output_format.value}, "
        f"output_dir={output_dir}"
    )

    for index, url in enumerate(urls, start=1):
        report(f"Downloading {index} of {len(urls)}:\n{url}")
        write_download_log(f"Downloading {index} of {len(urls)}: {url}")
        try:
            provider = registry.resolve(url)
            write_download_log(f"Resolved provider: {provider.name}")
            title = provider.download(url, output_dir, output_format)
        except Exception as error:
            result.failed.append((url, describe_error(error)))
            write_download_log(f"Failed: {url} -> {describe_error(error)}")
            write_error_log(
                error, context=f"URL: {url}", append=len(result.failed) > 1
            )
        else:
            write_download_log(f"Finished: {url} -> {title}")
            result.succeeded.append(title)

    write_download_log(
        f"Download batch complete: {len(result.succeeded)} succeeded, "
        f"{len(result.failed)} failed"
    )
    return result


def run_conversion_batch(file_paths, report):
    converter = FfmpegConverter()
    result = BatchResult()

    for index, path in enumerate(file_paths, start=1):
        report(f"Converting {index} of {len(file_paths)}:\n{Path(path).name}")
        try:
            output = converter.convert(path)
            result.succeeded.append(output)
        except Exception as error:
            result.failed.append((Path(path).name, describe_error(error)))

    return result
