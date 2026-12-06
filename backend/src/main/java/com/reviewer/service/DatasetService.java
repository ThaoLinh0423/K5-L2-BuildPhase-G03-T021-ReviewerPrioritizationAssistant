package com.reviewer.service;
import com.reviewer.enums.*;
import com.reviewer.exception.ApiException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import tools.jackson.databind.ObjectMapper;
import jakarta.annotation.PostConstruct;
import java.nio.file.*;
import java.util.*;
import java.security.MessageDigest;
@Service
public class DatasetService {
 public static final Set<String> CLASSES=Set.of("person","rider","bike","motor","car","truck","bus","traffic light","traffic sign","train");
 public record Label(String category,List<Double> coordinates,Double confidence) {}
 public record Box(String boxId,ErrorType status,Double errorProbability,Double impactWeight,Label original,Label predicted,String description) {}
 public record Image(String imageId,String imagePath,int width,int height,int originalOrder,double riskScore,double safetyScore,Double calibratedProbability,Map<String,Object> metadata,List<Box> boxes) {}
 public record Dataset(String schemaVersion,String dataset,String split,String coordinateFormat,int totalImages,List<Image> images) {}
 private final ObjectMapper mapper; private final Path root; private Dataset dataset; private String version; private Map<String,Image> images;
 public DatasetService(ObjectMapper mapper,@Value("${app.data-dir}") String root){this.mapper=mapper;this.root=Path.of(root).toAbsolutePath().normalize();}
 @PostConstruct void load() throws Exception {byte[] bytes=Files.readAllBytes(root.resolve("queue.json"));dataset=mapper.readValue(bytes,Dataset.class);version=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));if(!"xyxy_normalized".equals(dataset.coordinateFormat())||dataset.images().isEmpty()||dataset.totalImages()!=dataset.images().size())throw new IllegalArgumentException("Invalid dataset format or count");Map<String,Image> index=new LinkedHashMap<>();for(Image i:dataset.images()){if(index.putIfAbsent(i.imageId(),i)!=null||i.width()<=0||i.height()<=0||i.riskScore()<0||i.riskScore()>1||i.safetyScore()<0||i.calibratedProbability()!=null&&(i.calibratedProbability()<0||i.calibratedProbability()>1))throw new IllegalArgumentException("Invalid image: "+i.imageId());for(Box b:i.boxes()){if(b.original()!=null)validateLabel(b.original());if(b.predicted()!=null)validateLabel(b.predicted());}}images=Map.copyOf(index);}
 public String version(){return version;}
 public Dataset dataset(){return dataset;}
 public Image image(String id){Image i=images.get(id);if(i==null)throw ApiException.missing("Unknown image: "+id);return i;}
 public Path path(String id){try{Path p=root.resolve(image(id).imagePath()).toRealPath();if(!p.startsWith(root.toRealPath())||!Files.isRegularFile(p))throw ApiException.missing("Image unavailable");return p;}catch(java.io.IOException e){throw ApiException.missing("Image unavailable");}}
 public List<Image> ordered(ReviewMode mode){Comparator<Image> c=switch(mode){case SEQUENTIAL -> Comparator.comparingInt(Image::originalOrder);case STANDARD -> Comparator.comparingInt(i->rank(i,"risk_rank"));case SAFETY -> Comparator.comparingInt(i->rank(i,"safety_rank"));};return dataset.images().stream().sorted(c.thenComparingInt(Image::originalOrder).thenComparing(Image::imageId)).toList();}
 private int rank(Image i,String key){return i.metadata().get(key) instanceof Number n?n.intValue():Integer.MAX_VALUE;}
 public boolean available(String id){try{path(id);return true;}catch(ApiException e){return false;}}
 public List<Label> originals(Image i){return i.boxes().stream().map(Box::original).filter(Objects::nonNull).toList();}
 public List<Label> labels(List<Map<String,Object>> raw){return raw.stream().map(m->{try{Label l=mapper.convertValue(m,Label.class);validateLabel(l);return l;}catch(Exception e){throw ApiException.bad("Invalid bounding box");}}).toList();}
 private void validateLabel(Label l){List<Double> c=l.coordinates();if(!CLASSES.contains(l.category())||c==null||c.size()!=4||c.stream().anyMatch(v->v==null||!Double.isFinite(v)||v<0||v>1)||c.get(0)>=c.get(2)||c.get(1)>=c.get(3))throw ApiException.bad("Invalid label coordinates or category");}
 public String json(Object o){return mapper.writeValueAsString(o);}
 public Object parse(String s){return mapper.readValue(s,Object.class);}
}
