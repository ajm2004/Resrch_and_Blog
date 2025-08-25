"""Main entry point for the AI Research & Blog Writing Crew."""

import asyncio
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from config.settings import settings
from config.models import PipelineInput, PipelineOutput
from src.babyagi.researcher import BabyAGIResearcher
from src.crew.orchestrator import HybridOrchestrator

# Setup logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(settings.LOG_FILE) if settings.LOG_FILE else logging.NullHandler(),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)
console = Console()

app = typer.Typer(help="AI Research & Blog Writing Crew - Autonomous content creation pipeline")

class ResearchBlogPipeline:
    """Main pipeline orchestrator."""
    
    def __init__(self):
        self.researcher = BabyAGIResearcher()
        self.orchestrator = HybridOrchestrator()
        self.start_time = None
        
    async def run(self, pipeline_input: PipelineInput) -> PipelineOutput:
        """Run the complete pipeline."""
        self.start_time = time.time()
        
        logger.info(f"Starting pipeline for topic: {pipeline_input.topic}")
        console.print(f"🚀 Starting AI Research & Blog Writing Pipeline", style="bold green")
        console.print(f"📝 Topic: {pipeline_input.topic}")
        console.print(f"👥 Audience: {pipeline_input.target_audience}")
        console.print(f"📏 Target length: {pipeline_input.length_words} words")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            
            # Phase 1: Research
            research_task = progress.add_task("🔍 Conducting autonomous research...", total=None)
            research_start = time.time()
            
            research_brief = await self.researcher.research(pipeline_input)
            
            research_time = time.time() - research_start
            progress.update(research_task, description="✅ Research completed")
            progress.remove_task(research_task)
            
            # Save research brief
            research_path = settings.outputs_path / "research_brief.json"
            with open(research_path, 'w', encoding='utf-8') as f:
                # Use model_dump instead of dict() and convert HttpUrl to string
                data = research_brief.model_dump()
                json.dump(data, f, indent=2, default=str)
            
            console.print(f"📊 Research brief saved: {research_path}")
            
            # Phase 2: Content Creation
            crew_task = progress.add_task("✍️ Creating content with AI crew...", total=None)
            crew_start = time.time()
            
            blog_post, content_metrics, seo_report = await self.orchestrator.create_content(
                research_brief, pipeline_input
            )
            
            crew_time = time.time() - crew_start
            progress.update(crew_task, description="✅ Content creation completed")
            progress.remove_task(crew_task)
            
            # Save outputs
            draft_path = settings.outputs_path / "draft.md"
            final_path = settings.outputs_path / "final_blog_post.md"
            seo_path = settings.outputs_path / "seo_report.json"
            
            with open(final_path, 'w', encoding='utf-8') as f:
                f.write(blog_post.content)
            
            with open(seo_path, 'w', encoding='utf-8') as f:
                # Use model_dump instead of dict()
                data = seo_report.model_dump()
                json.dump(data, f, indent=2, default=str)
            
            # Phase 3: Publishing (if configured)
            publish_time = 0
            publish_results = []
            
            if settings.get_publishing_config():
                publish_task = progress.add_task("🚀 Publishing content...", total=None)
                publish_start = time.time()
                
                publishing_result = await self.orchestrator.publish_content(blog_post.content, pipeline_input)
                
                publish_time = time.time() - publish_start
                progress.update(publish_task, description="✅ Publishing completed")
                progress.remove_task(publish_task)
        
        # Create final output
        total_time = time.time() - self.start_time
        
        output = PipelineOutput(
            research_brief=research_brief,
            blog_post=blog_post,
            content_metrics=content_metrics,
            seo_report=seo_report,
            publish_results=publish_results,
            research_brief_path=str(research_path),
            draft_path=str(draft_path),
            final_path=str(final_path),
            seo_report_path=str(seo_path),
            total_execution_time=total_time,
            research_time=research_time,
            writing_time=crew_time - publish_time,
            editing_time=0,  # Included in crew time
            publishing_time=publish_time
        )
        
        # Save complete output
        output_path = settings.outputs_path / "pipeline_output.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output.dict(), f, indent=2, default=str)
        
        # Display results
        self._display_results(output)
        
        logger.info(f"Pipeline completed in {total_time:.2f} seconds")
        return output
    
    def _display_results(self, output: PipelineOutput):
        """Display pipeline results in a nice format."""
        console.print("\n🎉 Pipeline Completed Successfully!", style="bold green")
        
        # Summary table
        table = Table(title="Pipeline Results Summary")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="white")
        
        table.add_row("Total Execution Time", f"{output.total_execution_time:.2f}s")
        table.add_row("Research Time", f"{output.research_time:.2f}s")
        table.add_row("Writing Time", f"{output.writing_time:.2f}s")
        table.add_row("Word Count", str(output.blog_post.word_count))
        table.add_row("Sources Found", str(len(output.research_brief.sources)))
        table.add_row("SEO Score", f"{output.seo_report.seo_score:.1f}/100")
        table.add_row("Readability Score", f"{output.content_metrics.readability_score:.1f}")
        
        console.print(table)
        
        # File locations
        console.print("\n📁 Generated Files:", style="bold blue")
        console.print(f"  • Research Brief: {output.research_brief_path}")
        console.print(f"  • Final Blog Post: {output.final_path}")
        console.print(f"  • SEO Report: {output.seo_report_path}")
        
        if output.publish_results:
            console.print("\n🌐 Publishing Results:", style="bold blue")
            for result in output.publish_results:
                status_style = "green" if result.status == "success" else "red"
                console.print(f"  • {result.platform}: {result.status}", style=status_style)
                if result.url:
                    console.print(f"    URL: {result.url}")

@app.command()
def run(
    topic: str = typer.Argument(..., help="Research topic for the blog post"),
    tone: str = typer.Option("professional and informative", help="Writing tone"),
    audience: str = typer.Option("general readers", help="Target audience"),
    length: int = typer.Option(1000, help="Target word count"),
    keywords: str = typer.Option("", help="SEO keywords (comma-separated)"),
    output_dir: str = typer.Option("", help="Output directory (default: outputs)")
):
    """Run the AI Research & Blog Writing pipeline."""
    
    # Override output directory if provided
    if output_dir:
        settings.OUTPUTS_DIR = output_dir
        settings.ensure_directories()
    
    # Parse keywords
    seo_keywords = [k.strip() for k in keywords.split(",") if k.strip()] if keywords else []
    
    # Create pipeline input
    pipeline_input = PipelineInput(
        topic=topic,
        tone=tone,
        target_audience=audience,
        length_words=length,
        seo_keywords=seo_keywords
    )
    
    # Run pipeline
    pipeline = ResearchBlogPipeline()
    
    try:
        asyncio.run(pipeline.run(pipeline_input))
    except KeyboardInterrupt:
        console.print("\n⚠️ Pipeline interrupted by user", style="yellow")
        typer.Exit(1)
    except Exception as e:
        console.print(f"\n❌ Pipeline failed: {str(e)}", style="red")
        logger.exception("Pipeline execution failed")
        typer.Exit(1)

@app.command()
def config():
    """Show current configuration."""
    table = Table(title="Current Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="white")
    
    # API Keys (masked)
    table.add_row("Gemini API Key", "✅ Configured" if settings.GEMINI_API_KEY else "❌ Missing")
    table.add_row("Tavily API Key", "✅ Configured" if settings.TAVILY_API_KEY else "❌ Not set")
    table.add_row("SerpAPI Key", "✅ Configured" if settings.SERPAPI_API_KEY else "❌ Not set")
    
    # Models
    table.add_row("Default Model", settings.DEFAULT_MODEL)
    table.add_row("Fast Model", settings.FAST_MODEL)
    table.add_row("Temperature", str(settings.TEMPERATURE))
    
    # Paths
    table.add_row("Output Directory", str(settings.outputs_path))
    table.add_row("State Directory", str(settings.state_path))
    
    # Quality thresholds
    table.add_row("Readability Target", str(settings.READABILITY_TARGET))
    table.add_row("Max Research Tasks", str(settings.MAX_RESEARCH_TASKS))
    
    console.print(table)
    
    # Publishing config
    pub_config = settings.get_publishing_config()
    if pub_config:
        console.print("\n🌐 Publishing Platforms:", style="bold blue")
        for platform in pub_config.keys():
            console.print(f"  • {platform.capitalize()}: ✅ Configured")
    else:
        console.print("\n🌐 Publishing: ❌ No platforms configured", style="yellow")

@app.command()
def init():
    """Initialize a new project with example configuration."""
    console.print("🔧 Initializing AI Research & Blog Writing Crew...", style="bold blue")
    
    # Check if .env exists
    env_file = Path(".env")
    if not env_file.exists():
        # Copy example
        example_file = Path(".env.example")
        if example_file.exists():
            import shutil
            shutil.copy(example_file, env_file)
            console.print("✅ Created .env file from template")
        else:
            console.print("❌ .env.example not found", style="red")
    
    # Ensure directories
    settings.ensure_directories()
    console.print("✅ Created output directories")
    
    # Check dependencies
    try:
        import google.generativeai
        import pydantic
        import rich
        console.print("✅ Core dependencies installed")
    except ImportError as e:
        console.print(f"❌ Missing dependency: {e}", style="red")
        console.print("Run: pip install -r requirements.txt", style="yellow")
    
    console.print("\n🎯 Next steps:", style="bold green")
    console.print("1. Edit .env file with your API keys")
    console.print("2. Run: python main.py run 'Your research topic here'")
    console.print("3. Check the outputs/ directory for results")

if __name__ == "__main__":
    app()
