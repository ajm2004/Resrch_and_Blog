"""BabyAGI implementation for autonomous research."""

import asyncio
import json
import logging
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from config.settings import settings
from config.models import (
    PipelineInput, ResearchBrief, Source, Task, TaskStatus, SourceReputation
)
from config.prompts import PromptBuilder
from src.tools.web_search import WebSearchTool
from src.tools.content_tools import ContentExtractor
from .task_manager import TaskManager
from .memory import VectorMemory

logger = logging.getLogger(__name__)

class BabyAGIResearcher:
    """BabyAGI implementation for autonomous research tasks."""
    
    def __init__(self):
        self.task_manager = TaskManager()
        self.memory = VectorMemory()
        self.web_search = WebSearchTool()
        self.content_extractor = ContentExtractor()
        
        # LLM client will be initialized when needed
        self._llm_client = None
    
    @property
    def llm_client(self):
        """Lazy initialization of LLM client."""
        if self._llm_client is None:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._llm_client = genai.GenerativeModel(settings.DEFAULT_MODEL)
        return self._llm_client
    
    async def research(self, pipeline_input: PipelineInput) -> ResearchBrief:
        """Conduct autonomous research on the given topic."""
        logger.info(f"Starting research for topic: {pipeline_input.topic}")
        
        # Initialize with base tasks
        initial_tasks = self._generate_initial_tasks(pipeline_input)
        for task in initial_tasks:
            await self.task_manager.add_task(task)
        
        # Research execution loop
        research_data = {
            "sources": [],
            "insights": [],
            "contradictions": [],
            "sub_questions": [],
            "outline": [],
            "data_gaps": [],
            "recommended_keywords": []
        }
        
        start_time = datetime.utcnow()
        max_runtime = timedelta(minutes=settings.MAX_RUNTIME_MINUTES)
        
        while (datetime.utcnow() - start_time) < max_runtime:
            # Get next task
            task = await self.task_manager.get_next_task()
            if not task:
                break
            
            logger.info(f"Executing task: {task.description}")
            
            try:
                # Execute task
                result = await self._execute_task(task, pipeline_input, research_data)
                
                # Update task with result
                task.status = TaskStatus.COMPLETED
                task.result = result
                task.completed_at = datetime.utcnow()
                
                # Store in memory
                await self.memory.store_result(task.description, result)
                
                # Generate new tasks based on result
                new_tasks = await self._generate_follow_up_tasks(
                    task, result, pipeline_input, research_data
                )
                
                for new_task in new_tasks:
                    await self.task_manager.add_task(new_task)
                
                logger.info(f"Task completed: {task.description}")
                
            except Exception as e:
                logger.error(f"Task failed: {task.description}, Error: {str(e)}")
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                task.completed_at = datetime.utcnow()
            
            # Update task in manager
            await self.task_manager.update_task(task)
            
            # Check stop conditions
            if len(research_data["sources"]) >= pipeline_input.max_sources:
                logger.info("Reached maximum number of sources")
                break
        
        # Synthesize final research brief
        return await self._synthesize_research_brief(
            pipeline_input, research_data
        )
    
    def _generate_initial_tasks(self, pipeline_input: PipelineInput) -> List[Task]:
        """Generate initial research tasks."""
        tasks = [
            Task(
                id=str(uuid.uuid4()),
                description=f"Clarify scope and generate sub-questions for: {pipeline_input.topic}",
                priority=1
            ),
            Task(
                id=str(uuid.uuid4()),
                description=f"Search for recent news and articles about: {pipeline_input.topic}",
                priority=2
            ),
            Task(
                id=str(uuid.uuid4()),
                description=f"Find authoritative reports and studies on: {pipeline_input.topic}",
                priority=2
            ),
            Task(
                id=str(uuid.uuid4()),
                description=f"Search for expert opinions and analysis on: {pipeline_input.topic}",
                priority=3
            )
        ]
        
        return tasks
    
    async def _execute_task(self, task: Task, pipeline_input: PipelineInput, 
                          research_data: Dict[str, Any]) -> str:
        """Execute a specific research task."""
        task.started_at = datetime.utcnow()
        
        if "sub-questions" in task.description.lower() or "scope" in task.description.lower():
            return await self._generate_sub_questions(pipeline_input)
        
        elif "search" in task.description.lower():
            return await self._search_and_extract(task.description, pipeline_input, research_data)
        
        elif "analyze" in task.description.lower() or "synthesize" in task.description.lower():
            return await self._analyze_sources(research_data)
        
        elif "outline" in task.description.lower():
            return await self._generate_outline(pipeline_input, research_data)
        
        else:
            # Generic research task
            return await self._generic_research(task.description, pipeline_input)
    
    async def _generate_sub_questions(self, pipeline_input: PipelineInput) -> str:
        """Generate sub-questions for the research topic."""
        prompt = f"""
        For the topic "{pipeline_input.topic}" targeting {pipeline_input.target_audience}, 
        generate 3-5 specific sub-questions that should be addressed in a {pipeline_input.length_words}-word blog post.
        
        Consider:
        - What are the key aspects readers need to understand?
        - What current trends or developments are most relevant?
        - What practical implications should be covered?
        - What questions might {pipeline_input.target_audience} have?
        
        Return as a JSON array of questions.
        """
        
        response = await self._query_llm(prompt)
        
        try:
            questions = json.loads(response)
            return json.dumps({"sub_questions": questions})
        except:
            # Fallback: extract questions from text
            lines = response.split('\n')
            questions = [line.strip('- ').strip() for line in lines if line.strip() and '?' in line]
            return json.dumps({"sub_questions": questions[:5]})
    
    async def _search_and_extract(self, task_description: str, pipeline_input: PipelineInput,
                                research_data: Dict[str, Any]) -> str:
        """Search for sources and extract content."""
        # Determine search query from task description
        if "news" in task_description.lower():
            query = f"{pipeline_input.topic} news {datetime.now().year}"
        elif "reports" in task_description.lower() or "studies" in task_description.lower():
            query = f"{pipeline_input.topic} research report study"
        elif "expert" in task_description.lower():
            query = f"{pipeline_input.topic} expert analysis opinion"
        else:
            query = pipeline_input.topic
        
        # Search for sources
        search_results = await self.web_search.search(
            query, 
            max_results=5,
            source_types=pipeline_input.source_types
        )
        
        sources_found = []
        
        for result in search_results[:3]:  # Limit to avoid overwhelming
            try:
                # Extract content
                content = await self.content_extractor.extract_content(result['url'])
                
                # Create source object
                source = Source(
                    title=result['title'],
                    url=result['url'],
                    site=result.get('site', ''),
                    reputation=self._assess_source_reputation(result),
                    date=result.get('date'),
                    content_snippet=content[:500] if content else "",
                    confidence_score=result.get('score', 0.5)
                )
                
                # Extract key findings using LLM
                findings_prompt = f"""
                Extract 3-5 key findings from this content relevant to "{pipeline_input.topic}":
                
                Title: {source.title}
                Content: {content[:2000]}
                
                Return as JSON array of strings.
                """
                
                findings_response = await self._query_llm(findings_prompt)
                try:
                    findings = json.loads(findings_response)
                    source.key_findings = findings if isinstance(findings, list) else [findings_response]
                except:
                    source.key_findings = [findings_response]
                
                sources_found.append(source)
                research_data["sources"].append(source)
                
            except Exception as e:
                logger.warning(f"Failed to process source {result['url']}: {str(e)}")
                continue
        
        return json.dumps({
            "sources_found": len(sources_found),
            "sources": [s.dict() for s in sources_found]
        })
    
    async def _analyze_sources(self, research_data: Dict[str, Any]) -> str:
        """Analyze sources for insights and contradictions."""
        if not research_data["sources"]:
            return json.dumps({"insights": [], "contradictions": []})
        
        # Prepare source summaries for analysis
        source_summaries = []
        for source in research_data["sources"]:
            summary = f"Source: {source.title}\nFindings: {'; '.join(source.key_findings)}"
            source_summaries.append(summary)
        
        sources_text = "\n\n".join(source_summaries)
        
        analysis_prompt = f"""
        Analyze these research sources and identify:
        1. Key insights that emerge across multiple sources
        2. Contradictions or conflicting information
        3. Patterns and trends
        
        Sources:
        {sources_text}
        
        Return as JSON with "insights" and "contradictions" arrays.
        """
        
        response = await self._query_llm(analysis_prompt)
        
        try:
            analysis = json.loads(response)
            research_data["insights"].extend(analysis.get("insights", []))
            research_data["contradictions"].extend(analysis.get("contradictions", []))
            return response
        except:
            return json.dumps({"insights": [], "contradictions": []})
    
    async def _generate_outline(self, pipeline_input: PipelineInput, 
                              research_data: Dict[str, Any]) -> str:
        """Generate blog post outline based on research."""
        sources_summary = "\n".join([
            f"- {s.title}: {'; '.join(s.key_findings[:2])}"
            for s in research_data["sources"][:5]
        ])
        
        insights_summary = "\n".join([f"- {insight}" for insight in research_data["insights"][:5]])
        
        outline_prompt = f"""
        Create a detailed outline for a {pipeline_input.length_words}-word blog post about "{pipeline_input.topic}"
        for {pipeline_input.target_audience} with a {pipeline_input.tone} tone.
        
        Key research findings:
        {sources_summary}
        
        Key insights:
        {insights_summary}
        
        Structure should include:
        1. Compelling introduction (hook + context)
        2. 3-5 main sections with clear H2 headings
        3. Actionable conclusion
        
        Return as JSON array of section titles.
        """
        
        response = await self._query_llm(outline_prompt)
        
        try:
            outline = json.loads(response)
            research_data["outline"] = outline if isinstance(outline, list) else [response]
            return json.dumps({"outline": research_data["outline"]})
        except:
            # Fallback: extract headings from text
            lines = response.split('\n')
            outline = [line.strip('- ').strip() for line in lines if line.strip()]
            research_data["outline"] = outline
            return json.dumps({"outline": outline})
    
    async def _generic_research(self, task_description: str, pipeline_input: PipelineInput) -> str:
        """Handle generic research tasks."""
        prompt = f"""
        {task_description}
        
        Context: Researching "{pipeline_input.topic}" for {pipeline_input.target_audience}
        
        Provide specific, actionable findings that would be valuable for this audience.
        """
        
        return await self._query_llm(prompt)
    
    async def _generate_follow_up_tasks(self, completed_task: Task, result: str,
                                      pipeline_input: PipelineInput,
                                      research_data: Dict[str, Any]) -> List[Task]:
        """Generate follow-up tasks based on completed task results."""
        new_tasks = []
        
        # Parse result to identify gaps or opportunities
        if "sources_found" in result and research_data["sources"]:
            # If we have sources, analyze them
            if len(research_data["sources"]) >= 3 and not research_data["insights"]:
                new_tasks.append(Task(
                    id=str(uuid.uuid4()),
                    description="Analyze sources for key insights and contradictions",
                    priority=2
                ))
        
        if research_data["insights"] and not research_data["outline"]:
            new_tasks.append(Task(
                id=str(uuid.uuid4()),
                description="Generate blog post outline based on research findings",
                priority=1
            ))
        
        # Generate SEO keywords task
        if len(research_data["sources"]) >= 2 and not research_data["recommended_keywords"]:
            new_tasks.append(Task(
                id=str(uuid.uuid4()),
                description=f"Generate SEO keywords for {pipeline_input.topic} targeting {pipeline_input.target_audience}",
                priority=3
            ))
        
        return new_tasks
    
    def _assess_source_reputation(self, search_result: Dict[str, Any]) -> SourceReputation:
        """Assess the reputation of a source."""
        url = search_result.get('url', '').lower()
        site = search_result.get('site', '').lower()
        
        # High reputation domains
        high_rep_domains = [
            'reuters.com', 'bbc.com', 'nytimes.com', 'wsj.com', 'ft.com',
            'nature.com', 'science.org', 'ieee.org', 'acm.org',
            'harvard.edu', 'mit.edu', 'stanford.edu', '.gov', '.edu'
        ]
        
        # Medium reputation domains
        medium_rep_domains = [
            'techcrunch.com', 'wired.com', 'arstechnica.com', 'venturebeat.com',
            'medium.com', 'towards', 'forbes.com', 'businessinsider.com'
        ]
        
        for domain in high_rep_domains:
            if domain in url or domain in site:
                return SourceReputation.HIGH
        
        for domain in medium_rep_domains:
            if domain in url or domain in site:
                return SourceReputation.MEDIUM
        
        return SourceReputation.UNKNOWN
    
    async def _synthesize_research_brief(self, pipeline_input: PipelineInput,
                                       research_data: Dict[str, Any]) -> ResearchBrief:
        """Synthesize all research into a final brief."""
        
        # Generate recommended keywords if not done
        if not research_data["recommended_keywords"]:
            keywords_prompt = f"""
            Based on the topic "{pipeline_input.topic}" and target audience "{pipeline_input.target_audience}",
            suggest 5-8 SEO keywords that would be valuable for a blog post.
            
            Consider:
            - Search volume potential
            - Relevance to topic
            - Competition level
            - Long-tail variations
            
            Return as JSON array of strings.
            """
            
            keywords_response = await self._query_llm(keywords_prompt)
            try:
                keywords = json.loads(keywords_response)
                research_data["recommended_keywords"] = keywords if isinstance(keywords, list) else []
            except:
                research_data["recommended_keywords"] = pipeline_input.seo_keywords
        
        # Calculate overall confidence score
        source_scores = [s.confidence_score for s in research_data["sources"] if s.confidence_score > 0]
        confidence_score = sum(source_scores) / len(source_scores) if source_scores else 0.5
        
        return ResearchBrief(
            topic=pipeline_input.topic,
            sub_questions=research_data.get("sub_questions", []),
            sources=research_data.get("sources", []),
            insights=research_data.get("insights", []),
            contradictions=research_data.get("contradictions", []),
            outline=research_data.get("outline", []),
            data_gaps=research_data.get("data_gaps", []),
            recommended_keywords=research_data.get("recommended_keywords", []),
            confidence_score=confidence_score
        )
    
    async def _query_llm(self, prompt: str, max_retries: int = 3) -> str:
        """Query the LLM with the given prompt with retry logic."""
        import asyncio
        
        for attempt in range(max_retries):
            try:
                response = self.llm_client.generate_content(prompt)
                
                # Check if response has valid content
                if hasattr(response, 'text') and response.text:
                    return response.text
                elif hasattr(response, 'candidates') and response.candidates:
                    # Try to extract text from candidates
                    for candidate in response.candidates:
                        if hasattr(candidate, 'content') and candidate.content:
                            if hasattr(candidate.content, 'parts') and candidate.content.parts:
                                for part in candidate.content.parts:
                                    if hasattr(part, 'text') and part.text:
                                        return part.text
                
                # If we get here, no valid text was found
                error_msg = f"No valid response content (attempt {attempt + 1}/{max_retries})"
                logger.warning(error_msg)
                
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue
                else:
                    return "Error: No valid response content generated"
                    
            except Exception as e:
                error_msg = f"LLM query failed (attempt {attempt + 1}/{max_retries}): {str(e)}"
                logger.error(error_msg)
                
                if attempt < max_retries - 1:
                    # Wait with exponential backoff
                    wait_time = 2 ** attempt
                    logger.info(f"Waiting {wait_time}s before retry...")
                    await asyncio.sleep(wait_time)
                else:
                    return f"Error: Unable to generate response after {max_retries} attempts - {str(e)}"
        
        return "Error: Maximum retries exceeded"
